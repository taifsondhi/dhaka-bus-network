/*
 * ui.c
 */
#include <stdio.h>
#include <string.h>

#include "ui.h"

const char *C_RED = "\033[31m", *C_GRN = "\033[32m", *C_YEL = "\033[33m",
           *C_CYN = "\033[36m", *C_DIM = "\033[2m",  *C_BLD = "\033[1m",
           *C_RST = "\033[0m";

void colors_off(void)
{
    C_RED = C_GRN = C_YEL = C_CYN = C_DIM = C_BLD = C_RST = "";
}

void rule(void)
{
    printf("%s======================================================================%s\n", C_DIM, C_RST);
}

void heading(const char *title)
{
    printf("\n");
    rule();
    printf(" %s%s%s\n", C_BLD, title, C_RST);
    rule();
}

int read_line(const char *prompt, char *buf, size_t size)
{
    if (prompt) {
        printf("%s", prompt);
        fflush(stdout);
    }
    if (!fgets(buf, (int)size, stdin)) return 0;
    size_t n = strlen(buf);
    if (n > 0 && buf[n - 1] == '\n') buf[--n] = '\0';
    else if (n == size - 1) {                 /* line too long: drop the rest */
        int c;
        while ((c = getchar()) != '\n' && c != EOF) {}
    }
    return 1;
}

int read_int(const char *prompt, int lo, int hi, int *out)
{
    char buf[64];
    for (;;) {
        if (!read_line(prompt, buf, sizeof buf)) return 0;
        if (sscanf(buf, "%d", out) == 1 && *out >= lo && *out <= hi) return 1;
        printf("%s  Please enter a number from %d to %d.%s\n", C_RED, lo, hi, C_RST);
    }
}

void pause_enter(void)
{
    char b[8];
    read_line("\n  [press Enter to continue] ", b, sizeof b);
}
