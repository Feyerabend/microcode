/* switches: an event-driven simulator of transistors as switches.

   switches [-t] [-v file.vcd] [-l limit] net.txt  < stimulus

   The netlist has one item per line:
       input NAME          a node the stimulus sets
       output NAME         a node to watch (counted in the glitches)
       nmos G A B          a switch between A and B, closed while G is 1
       pmos G A B          a switch between A and B, closed while G is 0
   and # starts a comment. vdd and gnd are two nodes always there, always
   1 and 0. The stimulus is gates's, on stdin:
       at T set NAME 0|1
       at T set BUS VALUE  a bus is the nodes NAME[0], NAME[1], ...
       at T print NAME...

   Three values, 0, 1 and x, and every node but vdd and gnd starts at x.
   A switch whose G is x may be open or closed. Two strengths: vdd, gnd
   and the inputs drive; every other node only keeps its charge. A node's
   value is found from the nodes it is joined to by closed switches: the
   value of the drivers among them, if there are any, x if they disagree;
   otherwise the charge they hold, x if it differs. That is done twice,
   once with every x switch open and once with every one closed. Where the
   two agree, that is the value; where not, x.

   A node that the switches give a new value changes one time unit later:
   every switching stage is one delay, a transport delay, as gates's gates.

   Exit status: 0, 1 for a bad netlist or stimulus, 2 when the circuit is
   still changing at the limit. */

#include <ctype.h>
#include <errno.h>
#include <inttypes.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint64_t Time;

enum { X = 2 };
static const char value_char[] = "01x";

enum { INTERNAL, INPUT, VDD, GND };
enum { NMOS, PMOS };
enum { OPEN, CLOSED, MAYBE };

typedef struct {
    char *name;
    int value;        /* now: 0, 1 or X */
    int projected;    /* after every change already scheduled */
    int kind;         /* INTERNAL, INPUT, VDD or GND */
    int output;
    int *chan, nchan, capchan;    /* the switches it is an end of */
    int *gate, ngate, capgate;    /* the switches it is the gate of */
    int changes;      /* since the last set of an input */
    int marked;       /* to be found again at this time */
    unsigned seen, seen_min;      /* the last search that reached it */
    unsigned done;    /* the last time it was found */
    int found;        /* the value found for it, in this search */
    int fought;       /* and whether its narrow group had a fight */
    char vcd[8];
} Node;

typedef struct {
    int type, g, a, b;
} Switch;

static Node *nodes;
static int nnodes, capnodes;
static Switch *sw;
static int nsw, capsw;
static int fights;    /* changes of a node to x, by drivers of 0 and of 1 */

static const char *where;
static int lineno;

static void die(const char *fmt, ...)
{
    va_list ap;
    if (where)
        fprintf(stderr, "switches: %s:%d: ", where, lineno);
    else
        fprintf(stderr, "switches: ");
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fputc('\n', stderr);
    exit(1);
}

static char *copy(const char *s)
{
    char *c = malloc(strlen(s) + 1);
    if (!c)
        die("out of memory");
    return strcpy(c, s);
}

static void *grow(void *p, int *cap, size_t size)
{
    *cap = *cap ? *cap * 2 : 16;
    p = realloc(p, (size_t)*cap * size);
    if (!p)
        die("out of memory");
    return p;
}

/* Names, in an open hash table of node indices. */

static int *table;
static int tablesize;

static unsigned hash(const char *s)
{
    unsigned h = 2166136261u;
    while (*s)
        h = (h ^ (unsigned char)*s++) * 16777619u;
    return h;
}

static int lookup(const char *name)
{
    if (!tablesize)
        return -1;
    for (unsigned i = hash(name) & (tablesize - 1);; i = (i + 1) & (tablesize - 1)) {
        if (table[i] < 0)
            return -1;
        if (strcmp(nodes[table[i]].name, name) == 0)
            return table[i];
    }
}

static void insert(int n)
{
    if (2 * (nnodes + 1) > tablesize) {
        int old = tablesize, *oldt = table;
        tablesize = tablesize ? tablesize * 2 : 64;
        table = malloc(sizeof(int) * tablesize);
        if (!table)
            die("out of memory");
        for (int i = 0; i < tablesize; i++)
            table[i] = -1;
        for (int i = 0; i < old; i++)
            if (oldt[i] >= 0)
                insert(oldt[i]);
        free(oldt);
    }
    unsigned i = hash(nodes[n].name) & (tablesize - 1);
    while (table[i] >= 0)
        i = (i + 1) & (tablesize - 1);
    table[i] = n;
}

/* As in gates, with one more character: a '.', which gates does not
   allow, for the nodes inside a gate that cmos.py names, as m.s. */
static int valid_name(const char *s)
{
    if (!isalpha((unsigned char)*s) && *s != '_')
        return 0;
    while (isalnum((unsigned char)*s) || *s == '_' || *s == '.')
        s++;
    if (*s == '[') {
        s++;
        if (!isdigit((unsigned char)*s))
            return 0;
        while (isdigit((unsigned char)*s))
            s++;
        if (*s++ != ']')
            return 0;
    }
    return *s == 0;
}

static int node(const char *name)
{
    int n = lookup(name);
    if (n >= 0)
        return n;
    if (!valid_name(name))
        die("'%s' is not a node name", name);
    if (nnodes == capnodes)
        nodes = grow(nodes, &capnodes, sizeof(Node));
    n = nnodes;
    memset(&nodes[n], 0, sizeof(Node));
    nodes[n].name = copy(name);
    nodes[n].value = nodes[n].projected = X;
    insert(n);
    nnodes++;
    return n;
}

static void add(int **list, int *len, int *cap, int s)
{
    if (*len && (*list)[*len - 1] == s)
        return;
    if (*len == *cap)
        *list = grow(*list, cap, sizeof(int));
    (*list)[(*len)++] = s;
}

static int split(char *line, char **word, int max)
{
    char *hash_ = strchr(line, '#');
    int n = 0;
    if (hash_)
        *hash_ = 0;
    for (char *p = strtok(line, " \t\r\n"); p; p = strtok(NULL, " \t\r\n")) {
        if (n == max)
            return max + 1;
        word[n++] = p;
    }
    return n;
}

static void read_netlist(const char *path)
{
    FILE *f = fopen(path, "r");
    char line[1024], *word[5];
    if (!f)
        die("%s: %s", path, strerror(errno));
    int vdd = node("vdd"), gnd = node("gnd");
    nodes[vdd].kind = VDD;
    nodes[vdd].value = nodes[vdd].projected = 1;
    nodes[gnd].kind = GND;
    nodes[gnd].value = nodes[gnd].projected = 0;
    where = path;
    lineno = 0;
    while (fgets(line, sizeof line, f)) {
        lineno++;
        int n = split(line, word, 4);
        if (n == 0)
            continue;
        if (strcmp(word[0], "input") == 0 || strcmp(word[0], "output") == 0) {
            if (n != 2)
                die("%s takes one name", word[0]);
            int k = node(word[1]);
            if (word[0][0] == 'i') {
                if (nodes[k].kind != INTERNAL)
                    die("%s cannot be an input", word[1]);
                nodes[k].kind = INPUT;
            } else {
                nodes[k].output = 1;
            }
            continue;
        }
        int type = strcmp(word[0], "nmos") == 0 ? NMOS : strcmp(word[0], "pmos") == 0 ? PMOS : -1;
        if (type < 0)
            die("'%s' is not a switch: nmos or pmos", word[0]);
        if (n != 4)
            die("%s takes a gate and two ends", word[0]);
        if (nsw == capsw)
            sw = grow(sw, &capsw, sizeof(Switch));
        Switch *s = &sw[nsw];
        s->type = type;
        s->g = node(word[1]);
        s->a = node(word[2]);
        s->b = node(word[3]);
        if (s->a == s->b)
            die("%s's two ends are the same node", word[0]);
        add(&nodes[s->g].gate, &nodes[s->g].ngate, &nodes[s->g].capgate, nsw);
        add(&nodes[s->a].chan, &nodes[s->a].nchan, &nodes[s->a].capchan, nsw);
        add(&nodes[s->b].chan, &nodes[s->b].nchan, &nodes[s->b].capchan, nsw);
        nsw++;
    }
    fclose(f);
    where = NULL;
    for (int k = 0; k < nnodes; k++)
        if (nodes[k].kind == INTERNAL && nodes[k].nchan == 0)
            die("%s is neither an input nor the end of a switch", nodes[k].name);
}

static int state(const Switch *s)
{
    int g = nodes[s->g].value;
    if (g == X)
        return MAYBE;
    return (g == 1) == (s->type == NMOS) ? CLOSED : OPEN;
}

static int other(const Switch *s, int k)
{
    return s->a == k ? s->b : s->a;
}

/* The search: the nodes joined to a node by closed switches, and by maybe
   closed ones too when wide. It does not go on through a driver, vdd, gnd
   or an input: a driver's value does not depend on what is behind it. */

static int *stack, *group, *members;
static unsigned stamp, round_;

static int is_driver(int k)
{
    return nodes[k].kind != INTERNAL;
}

/* The nodes of the group of k, into group[]; returns how many. */
static int search(int k, int wide, unsigned mark)
{
    int ng = 0, sp = 0;
    unsigned *seen = wide ? &nodes[k].seen : &nodes[k].seen_min;
    *seen = mark;
    stack[sp++] = k;
    while (sp) {
        int v = stack[--sp];
        group[ng++] = v;
        if (is_driver(v))
            continue;
        for (int i = 0; i < nodes[v].nchan; i++) {
            const Switch *s = &sw[nodes[v].chan[i]];
            int st = state(s);
            if (st == OPEN || (st == MAYBE && !wide))
                continue;
            int u = other(s, v);
            unsigned *su = wide ? &nodes[u].seen : &nodes[u].seen_min;
            if (*su != mark) {
                *su = mark;
                stack[sp++] = u;
            }
        }
    }
    return ng;
}

/* The value of a group: its drivers', or failing them, its charge. */
static int value_of(const int *g, int ng, int *fight)
{
    int drv[3] = {0, 0, 0}, chg[3] = {0, 0, 0};
    for (int i = 0; i < ng; i++)
        (is_driver(g[i]) ? drv : chg)[nodes[g[i]].value]++;
    *fight = drv[0] && drv[1];
    const int *c = drv[0] || drv[1] || drv[X] ? drv : chg;
    if (!c[0] && !c[1] && !c[X])
        return X;
    return c[X] || (c[0] && c[1]) ? X : c[1] ? 1 : 0;
}

/* The events: a binary heap ordered by time, then by when they were made. */

typedef struct {
    Time time;
    uint64_t seq;
    int node, value;
} Event;

static Event *heap;
static int nheap, capheap;
static uint64_t seq;

static int before(const Event *a, const Event *b)
{
    return a->time < b->time || (a->time == b->time && a->seq < b->seq);
}

static void push(Time t, int k, int v)
{
    if (nheap == capheap)
        heap = grow(heap, &capheap, sizeof(Event));
    int i = nheap++;
    Event e = {t, seq++, k, v};
    while (i > 0 && before(&e, &heap[(i - 1) / 2])) {
        heap[i] = heap[(i - 1) / 2];
        i = (i - 1) / 2;
    }
    heap[i] = e;
}

static Event pop(void)
{
    Event top = heap[0], last = heap[--nheap];
    int i = 0;
    for (;;) {
        int c = 2 * i + 1;
        if (c >= nheap)
            break;
        if (c + 1 < nheap && before(&heap[c + 1], &heap[c]))
            c++;
        if (!before(&heap[c], &last))
            break;
        heap[i] = heap[c];
        i = c;
    }
    heap[i] = last;
    return top;
}

/* The stimulus: commands, kept in the order of their times. */

typedef struct {
    Time time;
    int print;
    int *bits, nbits;
    char *name;
    uint64_t value;
} Command;

static Command *cmds;
static int ncmds, capcmds;

static void resolve(Command *c, const char *name)
{
    int k = lookup(name), cap = 0;
    c->name = copy(name);
    c->bits = NULL;
    c->nbits = 0;
    if (k >= 0) {
        c->bits = grow(NULL, &cap, sizeof(int));
        c->bits[c->nbits++] = k;
        return;
    }
    for (;;) {
        char bit[300];
        snprintf(bit, sizeof bit, "%s[%d]", name, c->nbits);
        if ((k = lookup(bit)) < 0)
            break;
        if (c->nbits == cap)
            c->bits = grow(c->bits, &cap, sizeof(int));
        c->bits[c->nbits++] = k;
    }
    if (c->nbits == 0)
        die("no node or bus named %s", name);
    if (c->nbits > 64)
        die("%s is wider than 64 bits", name);
}

static Command *new_command(Time t, int print)
{
    if (ncmds == capcmds)
        cmds = grow(cmds, &capcmds, sizeof(Command));
    if (ncmds && t < cmds[ncmds - 1].time)
        die("times must not go back");
    Command *c = &cmds[ncmds++];
    c->time = t;
    c->print = print;
    return c;
}

static void read_stimulus(FILE *f)
{
    char line[4096], *word[260];
    where = "stdin";
    lineno = 0;
    while (fgets(line, sizeof line, f)) {
        lineno++;
        int n = split(line, word, 258);
        if (n == 0)
            continue;
        if (n > 258)
            die("too many names on a line");
        char *end;
        if (n < 3 || strcmp(word[0], "at") != 0 || !isdigit((unsigned char)word[1][0]))
            die("expected 'at T set NAME VALUE' or 'at T print NAME...'");
        Time t = strtoull(word[1], &end, 10);
        if (*end)
            die("'%s' is not a time", word[1]);
        if (strcmp(word[2], "set") == 0) {
            if (n != 5)
                die("set takes a name and a value");
            Command *c = new_command(t, 0);
            resolve(c, word[3]);
            errno = 0;
            c->value = strtoull(word[4], &end, 0);
            if (*end || errno || word[4][0] == '-')
                die("'%s' is not a value", word[4]);
            if (c->nbits < 64 && c->value >> c->nbits)
                die("%s does not fit in %s", word[4], word[3]);
            for (int i = 0; i < c->nbits; i++)
                if (nodes[c->bits[i]].kind != INPUT)
                    die("%s is not an input", nodes[c->bits[i]].name);
        } else if (strcmp(word[2], "print") == 0) {
            for (int i = 3; i < n; i++)
                resolve(new_command(t, 1), word[i]);
        } else {
            die("expected set or print, not '%s'", word[2]);
        }
    }
    where = NULL;
}

/* The trace and the VCD. */

static int trace;
static FILE *vcd;
static Time vcd_time = (Time)-1;

static void vcd_header(void)
{
    fprintf(vcd, "$timescale 1ns $end\n$scope module net $end\n");
    for (int k = 0; k < nnodes; k++) {
        int m = k, n = 0;
        do {
            nodes[k].vcd[n++] = (char)('!' + m % 94);
            m /= 94;
        } while (m && n < 7);
        nodes[k].vcd[n] = 0;
        char *br = strchr(nodes[k].name, '[');
        if (br)
            fprintf(vcd, "$var wire 1 %s %.*s %s $end\n", nodes[k].vcd,
                    (int)(br - nodes[k].name), nodes[k].name, br);
        else
            fprintf(vcd, "$var wire 1 %s %s $end\n", nodes[k].vcd, nodes[k].name);
    }
    fprintf(vcd, "$upscope $end\n$enddefinitions $end\n#0\n$dumpvars\n");
    for (int k = 0; k < nnodes; k++)
        fprintf(vcd, "%c%s\n", value_char[nodes[k].value], nodes[k].vcd);
    fprintf(vcd, "$end\n");
    vcd_time = 0;
}

static int *marked, nmarked;

static void mark(int k)
{
    if (!nodes[k].marked && !is_driver(k)) {
        nodes[k].marked = 1;
        marked[nmarked++] = k;
    }
}

static Time last_change, last_set;
static int have_set;
static uint64_t events, events_since_set;

static void change(Time t, int k, int v)
{
    Node *x = &nodes[k];
    x->value = v;
    x->changes++;
    events++;
    events_since_set++;
    last_change = t;
    if (trace)
        printf("%6" PRIu64 "  %s %c\n", t, x->name, value_char[v]);
    if (vcd) {
        if (t != vcd_time)
            fprintf(vcd, "#%" PRIu64 "\n", t);
        vcd_time = t;
        fprintf(vcd, "%c%s\n", value_char[v], x->vcd);
    }
    /* Its own group may now hold another charge, the switches it is the
       gate of have opened or closed, and their ends must be found again. */
    mark(k);
    for (int i = 0; i < x->nchan; i++)
        mark(other(&sw[x->chan[i]], k));
    for (int i = 0; i < x->ngate; i++) {
        mark(sw[x->gate[i]].a);
        mark(sw[x->gate[i]].b);
    }
}

/* Every marked node, after all the changes at t: its group, wide, and in
   it the narrow groups; each node takes the value both agree on, or x. */
static void evaluate_marked(Time t)
{
    round_++;
    for (int i = 0; i < nmarked; i++) {
        int k = marked[i];
        if (nodes[k].done == round_)
            continue;               /* found already, in an earlier one's group */
        int fight, ng = search(k, 1, ++stamp);
        int vwide = value_of(group, ng, &fight);
        memcpy(members, group, sizeof(int) * ng);
        unsigned narrow = ++stamp;
        for (int j = 0; j < ng; j++) {
            int m = members[j];
            if (is_driver(m) || nodes[m].seen_min == narrow)
                continue;
            int nn = search(m, 0, narrow);
            int v = value_of(group, nn, &fight);
            if (v != vwide)
                v = X;
            for (int q = 0; q < nn; q++) {
                nodes[group[q]].found = v;
                nodes[group[q]].fought = fight;
            }
        }
        for (int j = 0; j < ng; j++) {
            int m = members[j];
            if (is_driver(m))
                continue;
            nodes[m].done = round_;
            int v = nodes[m].found;
            if (v != nodes[m].projected) {
                if (v == X && nodes[m].fought)
                    fights++;
                nodes[m].projected = v;
                push(t + 1, m, v);
            }
        }
    }
    for (int i = 0; i < nmarked; i++)
        nodes[marked[i]].marked = 0;
    nmarked = 0;
}

static void print_command(const Command *c)
{
    uint64_t v = 0;
    for (int i = 0; i < c->nbits; i++) {
        if (nodes[c->bits[i]].value == X) {
            printf(" %s=x", c->name);
            return;
        }
        v |= (uint64_t)nodes[c->bits[i]].value << i;
    }
    if (c->nbits == 1)
        printf(" %s=%" PRIu64, c->name, v);
    else
        printf(" %s=0x%" PRIx64, c->name, v);
}

static void usage(void)
{
    fprintf(stderr, "usage: switches [-t] [-v file.vcd] [-l limit] net.txt < stimulus\n");
    exit(1);
}

int main(int argc, char **argv)
{
    const char *vcdpath = NULL, *path = NULL;
    Time limit = 1000000;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-t") == 0)
            trace = 1;
        else if (strcmp(argv[i], "-v") == 0 && i + 1 < argc)
            vcdpath = argv[++i];
        else if (strcmp(argv[i], "-l") == 0 && i + 1 < argc) {
            char *end;
            limit = strtoull(argv[++i], &end, 10);
            if (*end || !limit)
                usage();
        } else if (argv[i][0] == '-' || path)
            usage();
        else
            path = argv[i];
    }
    if (!path)
        usage();
    read_netlist(path);
    read_stimulus(stdin);
    if (vcdpath) {
        if (!(vcd = fopen(vcdpath, "w")))
            die("%s: %s", vcdpath, strerror(errno));
        vcd_header();
    }
    if (!(marked = malloc(sizeof(int) * (nnodes + 1))) ||
        !(stack = malloc(sizeof(int) * (nnodes + 1))) ||
        !(group = malloc(sizeof(int) * (nnodes + 1))) ||
        !(members = malloc(sizeof(int) * (nnodes + 1))))
        die("out of memory");

    /* Time 0: every node is found once. */
    for (int k = 0; k < nnodes; k++)
        mark(k);
    evaluate_marked(0);

    int ci = 0, printing = 0;
    Time t = 0;
    while (nheap || ci < ncmds) {
        t = nheap ? heap[0].time : cmds[ci].time;
        if (ci < ncmds && cmds[ci].time < t)
            t = cmds[ci].time;
        if (t > limit) {
            fflush(stdout);
            fprintf(stderr, "switches: still changing at %" PRIu64 ", after %" PRIu64
                    " events\n", limit, events);
            return 2;
        }
        int first = ci;
        for (; ci < ncmds && cmds[ci].time == t; ci++) {
            Command *c = &cmds[ci];
            if (c->print)
                continue;
            for (int i = 0; i < c->nbits; i++) {
                int k = c->bits[i], v = (int)(c->value >> i & 1);
                if (nodes[k].value == v)
                    continue;
                if (!have_set || last_set != t) {
                    have_set = 1;
                    last_set = t;
                    events_since_set = 0;
                    for (int m = 0; m < nnodes; m++)
                        nodes[m].changes = 0;
                }
                nodes[k].projected = v;
                change(t, k, v);
            }
        }
        while (nheap && heap[0].time == t) {
            Event e = pop();
            change(t, e.node, e.value);
        }
        evaluate_marked(t);
        for (int i = first; i < ci; i++) {
            if (!cmds[i].print)
                continue;
            if (!printing)
                printf("%6" PRIu64 " ", t);
            print_command(&cmds[i]);
            printing = 1;
            if (i + 1 == ci || !cmds[i + 1].print) {
                putchar('\n');
                printing = 0;
            }
        }
    }

    int glitches = 0;
    for (int k = 0; k < nnodes; k++)
        if (nodes[k].output && nodes[k].changes > 1)
            glitches++;
    printf("settled at %" PRIu64 ", %" PRIu64 " events; the last set, at %" PRIu64
           ": %" PRIu64 " later, %" PRIu64 " events, %d output%s glitched; "
           "%d switches, %d fight%s\n",
           last_change, events, last_set, last_change - last_set,
           events_since_set, glitches, glitches == 1 ? "" : "s", nsw, fights,
           fights == 1 ? "" : "s");
    if (vcd) {
        fprintf(vcd, "#%" PRIu64 "\n", t + 1);
        fclose(vcd);
    }
    return 0;
}
