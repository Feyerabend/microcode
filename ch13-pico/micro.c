/*
 * micro.c: chapter 13, the host's front end to machine.c.
 *
 * It loads a microprogram image and a macro program as chapter 5's micro
 * did, with the same checks and messages, and runs the machine in either
 * of its two ways:
 *
 *   micro [-p] [-s] [-c max] interp.hex [program.vm | rN=value ...]
 *
 *   -p   run from the decoded store (the default decodes every cycle)
 *   -s   at the end, to standard error: micro-cycles and instructions
 *   -c   stop with an error after max cycles (default 100000000)
 *
 * Chapter 5's -t and -d, the trace and the listing, stay there; this
 * machine is the same one.
 *
 * Exit status: the halt word's; 2 for a program file that cannot be
 * loaded; 3 for a micro-machine error.
 */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "machine.h"

static void host_out(int port, int byte)
{
    if (port) {                     /* standard error, after what is printed */
        fflush(stdout);
        fputc(byte, stderr);
    } else {
        putchar(byte);
    }
}

/* The image of masm.py: microwords, 'd <address>' dispatch entries and
 * 'm <address> <word>' data, as in chapter 5. */
static int load(const char *path)
{
    FILE *f = fopen(path, "r");
    char line[256];
    int lineno = 0;
    if (!f) { perror(path); return -1; }
    while (fgets(line, sizeof line, f)) {
        char *p = line, *end;
        unsigned long long w;
        const char *why;
        lineno++;
        if (strchr(p, '#')) *strchr(p, '#') = 0;
        while (isspace((unsigned char)*p)) p++;
        if (!*p) continue;
        if (*p == 'm' && isspace((unsigned char)p[1])) {      /* m <address> <word> */
            unsigned long a = strtoul(p + 1, &end, 16), v = 0;
            char *e2 = end;
            if (end != p + 1)
                v = strtoul(end, &e2, 16);
            if (end == p + 1 || e2 == end || a >= MEMSIZE || v > 0xffffffffUL) {
                fprintf(stderr, "%s:%d: bad data line\n", path, lineno);
                fclose(f); return -1;
            }
            while (isspace((unsigned char)*e2)) e2++;
            if (*e2) {
                fprintf(stderr, "%s:%d: bad data line\n", path, lineno);
                fclose(f); return -1;
            }
            M[a] = (uint32_t)v;
            continue;
        }
        if (*p == 'd' && isspace((unsigned char)p[1])) {      /* d <address> */
            unsigned long a = strtoul(p + 1, &end, 16);
            while (isspace((unsigned char)*end)) end++;
            if (*end || ndispatch == NDISP || a >= STORE) {
                fprintf(stderr, "%s:%d: bad dispatch entry\n", path, lineno);
                fclose(f); return -1;
            }
            dispatch[ndispatch++] = (unsigned)a;
            continue;
        }
        w = strtoull(p, &end, 16);
        if (end - p > 16) end = p;                          /* too many digits */
        while (end != p && isspace((unsigned char)*end)) end++;
        if (end == p || *end) {
            fprintf(stderr, "%s:%d: not a microword\n", path, lineno);
            fclose(f); return -1;
        }
        if (loaded == STORE) {
            fprintf(stderr, "%s:%d: control store full (%d words)\n",
                    path, lineno, STORE);
            fclose(f); return -1;
        }
        if ((why = check_word(w))) {
            fprintf(stderr, "%s:%d: %s\n", path, lineno, why);
            fclose(f); return -1;
        }
        store[loaded++] = w;
    }
    fclose(f);
    if (loaded == 0) { fprintf(stderr, "%s: no microwords\n", path); return -1; }
    if (ndispatch != 0 && ndispatch != NDISP) {
        fprintf(stderr, "%s: the dispatch table needs %d entries, not %d\n",
                path, NDISP, ndispatch);
        return -1;
    }
    return 0;
}

/* The macro program, with the checks and messages of section 7 of the
 * specification, in its order: chapter 5's, unchanged. */
static int load_program(const char *path)
{
    FILE *f = fopen(path, "rb");
    static unsigned char buf[8 + 4 * 65536 + 1];
    size_t len;
    int32_t n;
    const char *why = NULL;
    if (!f) { why = "cannot open"; goto bad; }
    len = fread(buf, 1, sizeof buf, f);
    fclose(f);
    if (len < 8) why = "too short to be a program";
    else if (memcmp(buf, "SVM", 3)) why = "not a program (wrong magic number)";
    else if (buf[3] != 1) why = "unknown format version";
    else {
        n = (int32_t)(buf[4] | buf[5] << 8 | buf[6] << 16 | (uint32_t)buf[7] << 24);
        if (n < 1 || n > 65536) why = "bad code length";
        else if (len < 8 + 4 * (size_t)n) why = "code ends early";
        else if (len > 8 + 4 * (size_t)n) why = "extra bytes after the code";
        else {
            for (int32_t i = 0; i < n; i++) {
                unsigned char *b = buf + 8 + 4 * i;
                M[i] = b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24;
            }
            r[0] = (uint32_t)n;
            return 0;
        }
    }
bad:
    fprintf(stderr, "%s: %s\n", path, why);
    return -1;
}

int main(int argc, char **argv)
{
    int pre = 0, stats = 0, macro = 0, i, status, bad;
    unsigned long max = 100000000;

    for (i = 1; i < argc && argv[i][0] == '-'; i++) {
        if (!strcmp(argv[i], "-p")) pre = 1;
        else if (!strcmp(argv[i], "-s")) stats = 1;
        else if (!strcmp(argv[i], "-c") && i + 1 < argc) max = strtoul(argv[++i], 0, 10);
        else goto usage;
    }
    if (i >= argc) goto usage;
    if (load(argv[i++]) < 0) return 3;
    if ((bad = check_addresses()) >= 1000) {
        fprintf(stderr, "micro: dispatch entry %d is past the program\n", bad - 1000);
        return 3;
    } else if (bad >= 0) {
        fprintf(stderr, "micro: word %03x goes to an address past the program\n", bad);
        return 3;
    }
    reset();
    if (i < argc && strchr(argv[i], '.') && !strchr(argv[i], '=')) {
        if (load_program(argv[i++]) < 0) return 2;
        macro = 1;
    }
    for (; i < argc; i++) {
        unsigned n;
        long long v;
        char *end;
        if (macro || sscanf(argv[i], "r%u=", &n) != 1 || n >= NREG) goto usage;
        v = strtoll(strchr(argv[i], '=') + 1, &end, 0);
        if (*end || v < -2147483648LL || v > 4294967295LL) goto usage;
        r[n] = (uint32_t)v;
    }

    out_byte = host_out;
    if (pre) {
        predecode();
        status = run_decoded(max);
    } else {
        status = run_words(max);
    }
    fflush(stdout);
    switch (status) {
    case STOP_MEMORY:
        fprintf(stderr, "micro: memory address %u out of range at %03x\n", stop_addr, stop_upc);
        return 3;
    case STOP_NOHALT:
        fprintf(stderr, "micro: no halt after %lu cycles\n", max);
        return 3;
    case STOP_OVERFLOW:
        fprintf(stderr, "micro: return stack overflow at %03x\n", stop_upc);
        return 3;
    case STOP_RET:
        fprintf(stderr, "micro: ret with nothing to return to at %03x\n", stop_upc);
        return 3;
    }
    if (stats)
        fprintf(stderr, "%lu cycles, %lu instructions\n", cycles, instructions);
    if (!macro) {
        printf("halted at %03x after %lu cycles\n", stop_upc, cycles);
        for (int k = 0; k < NREG; k++)
            printf("%sr%d=%08x", k ? " " : "", k, r[k]);
        printf("\n");
    }
    return status;

usage:
    fprintf(stderr, "usage: micro [-p] [-s] [-c max] interp.hex "
                    "[program.vm | rN=value ...]\n");
    return 3;
}
