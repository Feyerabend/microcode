/* gates: an event-driven simulator of a netlist of logic gates.

   gates [-t] [-v file.vcd] [-l limit] net.txt  < stimulus

   The netlist has one item per line:
       input NAME          a wire the stimulus sets
       output NAME         a wire to watch (counted in the glitches)
       delay N             the delay of the gates that follow (1 at first)
       GATE OUT IN1 [IN2]  not and buf take one input, the rest two:
                           and or nand nor xor xnor
   and # starts a comment. The stimulus, on stdin:
       at T set NAME 0|1
       at T set BUS VALUE  a bus is the wires NAME[0], NAME[1], ...
       at T print NAME...

   Three values: 0, 1 and x, not yet known. Every wire starts at x, an
   input until the stimulus sets it, and a gate gives x only when its known
   inputs do not decide it: an and with a 0 is 0, whatever the other. At
   time 0 every gate is evaluated once. The delay is a transport delay: a
   change on a gate's input is always seen on its output N later, however
   short the pulse.

   This is chapter 14's gates with x added: there every wire started at 0,
   and a latch, whose outputs feed its own inputs, began in a state no
   real latch is ever known to be in.

   Exit status: 0, 1 for a bad netlist or stimulus, 2 when the circuit is
   still changing at the limit (an oscillator). */

#include <ctype.h>
#include <errno.h>
#include <inttypes.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint64_t Time;

enum { X = 2 };       /* a value that is neither 0 nor 1 yet */
static const char value_char[] = "01x";

enum { NOT, BUF, AND, OR, NAND, NOR, XOR, XNOR };
static const char *gate_names[] = {"not", "buf", "and", "or",
                                   "nand", "nor", "xor", "xnor"};

typedef struct {
    char *name;
    int value;        /* now: 0, 1 or X */
    int projected;    /* after every change already scheduled */
    int driver;       /* the gate that drives it, or -1 */
    int input, output;
    int *fanout, nfanout, capfanout;
    int changes;      /* since the last set of an input */
    char vcd[8];      /* its identifier in the VCD */
} Wire;

typedef struct {
    int type, out, in[2], delay;
    int marked;
} Gate;

static int *marked, nmarked;   /* the gates to evaluate at this time */

static Wire *wires;
static int nwires, capwires;
static Gate *gates;
static int ngates, capgates;

static const char *where;   /* the file being read, for messages */
static int lineno;

static void die(const char *fmt, ...)
{
    va_list ap;
    if (where)
        fprintf(stderr, "gates: %s:%d: ", where, lineno);
    else
        fprintf(stderr, "gates: ");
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

/* Names, in an open hash table of wire indices. */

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
        if (strcmp(wires[table[i]].name, name) == 0)
            return table[i];
    }
}

static void insert(int w)
{
    if (2 * (nwires + 1) > tablesize) {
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
    unsigned i = hash(wires[w].name) & (tablesize - 1);
    while (table[i] >= 0)
        i = (i + 1) & (tablesize - 1);
    table[i] = w;
}

static int valid_name(const char *s)
{
    if (!isalpha((unsigned char)*s) && *s != '_')
        return 0;
    while (isalnum((unsigned char)*s) || *s == '_')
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

static int wire(const char *name)
{
    int w = lookup(name);
    if (w >= 0)
        return w;
    if (!valid_name(name))
        die("'%s' is not a wire name", name);
    if (nwires == capwires)
        wires = grow(wires, &capwires, sizeof(Wire));
    w = nwires;
    memset(&wires[w], 0, sizeof(Wire));
    wires[w].name = copy(name);
    wires[w].driver = -1;
    wires[w].value = wires[w].projected = X;
    insert(w);
    nwires++;
    return w;
}

static void add_fanout(int w, int g)
{
    Wire *x = &wires[w];
    if (x->nfanout && x->fanout[x->nfanout - 1] == g)
        return;     /* a gate with the same wire on both inputs */
    if (x->nfanout == x->capfanout)
        x->fanout = grow(x->fanout, &x->capfanout, sizeof(int));
    x->fanout[x->nfanout++] = g;
}

/* Up to 4 words on a line, after the comment is cut off. */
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
    int delay = 1;
    if (!f)
        die("%s: %s", path, strerror(errno));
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
            int w = wire(word[1]);
            if (word[0][0] == 'i')
                wires[w].input = 1;
            else
                wires[w].output = 1;
            continue;
        }
        if (strcmp(word[0], "delay") == 0) {
            char *end;
            long d = n == 2 ? strtol(word[1], &end, 10) : 0;
            if (n != 2 || *end || d < 1 || d > 1000000)
                die("delay takes a number from 1 to 1000000");
            delay = (int)d;
            continue;
        }
        int type = -1;
        for (int i = 0; i < 8; i++)
            if (strcmp(word[0], gate_names[i]) == 0)
                type = i;
        if (type < 0)
            die("'%s' is not a gate", word[0]);
        int arity = type <= BUF ? 1 : 2;
        if (n != 2 + arity)
            die("%s takes an output and %d input%s", word[0], arity,
                arity == 1 ? "" : "s");
        if (ngates == capgates)
            gates = grow(gates, &capgates, sizeof(Gate));
        Gate *g = &gates[ngates];
        g->type = type;
        g->delay = delay;
        g->marked = 0;
        g->out = wire(word[1]);
        g->in[0] = wire(word[2]);
        g->in[1] = arity == 2 ? wire(word[3]) : g->in[0];
        if (wires[g->out].driver >= 0)
            die("%s has two drivers", word[1]);
        wires[g->out].driver = ngates;
        add_fanout(g->in[0], ngates);
        if (g->in[1] != g->in[0])
            add_fanout(g->in[1], ngates);
        ngates++;
    }
    fclose(f);
    for (int w = 0; w < nwires; w++) {
        if (wires[w].input && wires[w].driver >= 0)
            die("%s is an input and driven by a gate", wires[w].name);
        if (!wires[w].input && wires[w].driver < 0)
            die("%s is neither an input nor driven by a gate", wires[w].name);
    }
    where = NULL;
}

static int inv(int a)
{
    return a == X ? X : !a;
}

static int eval(const Gate *g)
{
    int a = wires[g->in[0]].value, b = wires[g->in[1]].value;
    int and_ = a == 0 || b == 0 ? 0 : a == 1 && b == 1 ? 1 : X;
    int or_ = a == 1 || b == 1 ? 1 : a == 0 && b == 0 ? 0 : X;
    int xor_ = a == X || b == X ? X : a ^ b;
    switch (g->type) {
    case NOT:  return inv(a);
    case BUF:  return a;
    case AND:  return and_;
    case OR:   return or_;
    case NAND: return inv(and_);
    case NOR:  return inv(or_);
    case XOR:  return xor_;
    default:   return inv(xor_);
    }
}

/* The events: a binary heap ordered by time, then by when they were made. */

typedef struct {
    Time time;
    uint64_t seq;
    int wire, value;
} Event;

static Event *heap;
static int nheap, capheap;
static uint64_t seq;

static int before(const Event *a, const Event *b)
{
    return a->time < b->time || (a->time == b->time && a->seq < b->seq);
}

static void push(Time t, int w, int v)
{
    if (nheap == capheap)
        heap = grow(heap, &capheap, sizeof(Event));
    int i = nheap++;
    Event e = {t, seq++, w, v};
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
    int print;        /* or set */
    int *bits, nbits; /* a scalar, or a bus from bit 0 up */
    char *name;
    uint64_t value;
} Command;

static Command *cmds;
static int ncmds, capcmds;

/* A name is a wire, or the bus NAME[0], NAME[1], ... */
static void resolve(Command *c, const char *name)
{
    int w = lookup(name), cap = 0;
    c->name = copy(name);
    c->bits = NULL;
    c->nbits = 0;
    if (w >= 0) {
        c->bits = grow(NULL, &cap, sizeof(int));
        c->bits[c->nbits++] = w;
        return;
    }
    for (;;) {
        char bit[300];
        snprintf(bit, sizeof bit, "%s[%d]", name, c->nbits);
        if ((w = lookup(bit)) < 0)
            break;
        if (c->nbits == cap)
            c->bits = grow(c->bits, &cap, sizeof(int));
        c->bits[c->nbits++] = w;
    }
    if (c->nbits == 0)
        die("no wire or bus named %s", name);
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
                if (!wires[c->bits[i]].input)
                    die("%s is not an input", wires[c->bits[i]].name);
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
    for (int w = 0; w < nwires; w++) {
        /* identifiers from the printable characters ! to ~ */
        int k = w, n = 0;
        do {
            wires[w].vcd[n++] = (char)('!' + k % 94);
            k /= 94;
        } while (k && n < 7);
        wires[w].vcd[n] = 0;
        char *br = strchr(wires[w].name, '[');
        if (br)
            fprintf(vcd, "$var wire 1 %s %.*s %s $end\n", wires[w].vcd,
                    (int)(br - wires[w].name), wires[w].name, br);
        else
            fprintf(vcd, "$var wire 1 %s %s $end\n", wires[w].vcd, wires[w].name);
    }
    fprintf(vcd, "$upscope $end\n$enddefinitions $end\n#0\n$dumpvars\n");
    for (int w = 0; w < nwires; w++)
        fprintf(vcd, "x%s\n", wires[w].vcd);
    fprintf(vcd, "$end\n");
    vcd_time = 0;
}

static void mark(int g)
{
    if (!gates[g].marked) {
        gates[g].marked = 1;
        marked[nmarked++] = g;
    }
}

static Time last_change, last_set;
static int have_set;
static uint64_t events, events_since_set;

static void change(Time t, int w, int v)
{
    Wire *x = &wires[w];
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
    for (int i = 0; i < x->nfanout; i++)
        mark(x->fanout[i]);
}

static void evaluate_marked(Time t)
{
    /* Every gate an input of which changed at t, once, after all of the
       changes at t: so two inputs that change together make one event. */
    for (int i = 0; i < nmarked; i++) {
        int g = marked[i];
        gates[g].marked = 0;
        int v = eval(&gates[g]), out = gates[g].out;
        if (v != wires[out].projected) {
            wires[out].projected = v;
            push(t + (Time)gates[g].delay, out, v);
        }
    }
    nmarked = 0;
}

static void print_command(const Command *c)
{
    uint64_t v = 0;
    for (int i = 0; i < c->nbits; i++) {
        if (wires[c->bits[i]].value == X) {
            printf(" %s=x", c->name);       /* a bus with any bit not known */
            return;
        }
        v |= (uint64_t)wires[c->bits[i]].value << i;
    }
    if (c->nbits == 1)
        printf(" %s=%" PRIu64, c->name, v);
    else
        printf(" %s=0x%" PRIx64, c->name, v);
}

static void usage(void)
{
    fprintf(stderr, "usage: gates [-t] [-v file.vcd] [-l limit] net.txt < stimulus\n");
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

    /* Time 0: every gate looks at its inputs once. */
    if (!(marked = malloc(sizeof(int) * (ngates + 1))))
        die("out of memory");
    for (int g = 0; g < ngates; g++)
        mark(g);
    evaluate_marked(0);

    int ci = 0, printing = 0;
    Time t = 0;
    while (nheap || ci < ncmds) {
        t = nheap ? heap[0].time : cmds[ci].time;
        if (ci < ncmds && cmds[ci].time < t)
            t = cmds[ci].time;
        if (t > limit) {
            fflush(stdout);
            fprintf(stderr, "gates: still changing at %" PRIu64 ", after %" PRIu64
                    " events\n", limit, events);
            return 2;
        }
        int first = ci;
        for (; ci < ncmds && cmds[ci].time == t; ci++) {
            Command *c = &cmds[ci];
            if (c->print)
                continue;
            for (int i = 0; i < c->nbits; i++) {
                int w = c->bits[i], v = (int)(c->value >> i & 1);
                if (wires[w].value == v)
                    continue;
                if (!have_set || last_set != t) {
                    have_set = 1;
                    last_set = t;
                    events_since_set = 0;
                    for (int k = 0; k < nwires; k++)
                        wires[k].changes = 0;
                }
                wires[w].projected = v;
                change(t, w, v);
            }
        }
        while (nheap && heap[0].time == t) {
            Event e = pop();
            change(t, e.wire, e.value);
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
    for (int w = 0; w < nwires; w++)
        if (wires[w].output && wires[w].changes > 1)
            glitches++;
    printf("settled at %" PRIu64 ", %" PRIu64 " events; the last set, at %" PRIu64
           ": %" PRIu64 " later, %" PRIu64 " events, %d output%s glitched\n",
           last_change, events, last_set, last_change - last_set,
           events_since_set, glitches, glitches == 1 ? "" : "s");
    if (vcd) {
        fprintf(vcd, "#%" PRIu64 "\n", t + 1);
        fclose(vcd);
    }
    return 0;
}
