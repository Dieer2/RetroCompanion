/* The page's side of Open Adventure (MIT, part of Retro Companion). The game itself is not changed. */
#include "advent.h"
#include <editline/readline.h>
#include <string.h>

__attribute__((import_module("rc"), import_name("line"))) extern int rc_line(char *buf, int size);

char *readline(const char *prompt) {
	fputs(prompt, stdout);
	fflush(stdout);
	char *buf = calloc(1, 1024);
	if (rc_line(buf, 1000) < 0) {
		free(buf);
		return NULL;
	}
	return buf;
}

void add_history(const char *line) { (void)line; }

/* What the page may ask while the game waits for a line. A mode of its own: score() prints only for "scoregame". */
__attribute__((export_name("rc_score"))) int rc_score(void) { return score((enum termination)-1); }
__attribute__((export_name("rc_turns"))) int rc_turns(void) { return (int)game.turns; }
__attribute__((export_name("rc_place"))) const char *rc_place(void) {
	const char *s = locations[game.loc].description.small;
	return s ? s : "";
}
