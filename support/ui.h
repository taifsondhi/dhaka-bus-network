/*
 * ui.h - colours, headings and safe keyboard input
 */
#ifndef UI_H
#define UI_H

#include <stddef.h>

extern const char *C_RED, *C_GRN, *C_YEL, *C_CYN, *C_DIM, *C_BLD, *C_RST;

void colors_off(void);
void heading(const char *title);
void rule(void);

/* Reads one line; returns 0 at end of input. The newline is removed. */
int  read_line(const char *prompt, char *buf, size_t size);
int  read_int(const char *prompt, int lo, int hi, int *out);
void pause_enter(void);

#endif
