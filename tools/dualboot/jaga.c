// SPDX-License-Identifier: GPL-2.0
// jaga.c LIMIT : the guard of the dual boot. It restarts the phone when the other system has not said, within LIMIT
// seconds, that it is up. Without a new request that restart lands in Android.
//
// pmos-init starts it first of all, so it also covers a first stage that hangs. It needs nothing but itself: it keeps
// running after the switch to the root file system, when its own file is gone.
//   "I am up":  SIGUSR1 (pkill -USR1 kone-jaga). The guard then leaves.
//   hold:       while /tmp/tahan exists the clock stands still (the rescue shell).
//   new limit:  a number in /tmp/jaga.batas replaces LIMIT (seconds since the guard started).
#define _GNU_SOURCE
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/reboot.h>
#include <sys/wait.h>

static volatile sig_atomic_t up;
static int kmsg = -1;

static void on_up(int s) { (void)s; up = 1; }
static void say(const char *s) { if (kmsg >= 0 && write(kmsg, s, strlen(s)) < 0) return; }

static long limit_now(long limit)
{
	char b[24] = { 0 };
	int f = open("/tmp/jaga.batas", O_RDONLY | O_CLOEXEC);
	long n;

	if (f < 0)
		return limit;
	n = read(f, b, sizeof(b) - 1) > 0 ? atol(b) : 0;
	close(f);
	return n > 0 ? n : limit;
}

int main(int c, char **v)
{
	long limit = c > 1 ? atol(v[1]) : 300, t = 0;
	char m[96];
	pid_t p;
	int i;

	if (limit < 10)
		limit = 10;
	kmsg = open("/dev/kmsg", O_WRONLY | O_CLOEXEC);
	setsid();
	signal(SIGUSR1, on_up);
	signal(SIGTERM, SIG_IGN); signal(SIGHUP, SIG_IGN); signal(SIGINT, SIG_IGN); signal(SIGPIPE, SIG_IGN);
	snprintf(m, sizeof(m), "<5>kone-jaga: menjaga, batas %ld detik\n", limit);
	say(m);
	while (!up) {
		sleep(1);
		if (up)
			break;
		if (!access("/tmp/tahan", F_OK))
			continue;
		if (++t < limit_now(limit))
			continue;
		snprintf(m, sizeof(m), "<2>kone-jaga: tidak ada tanda hidup setelah %ld detik, restart ke Android\n", t);
		say(m);
		p = fork();		/* the disk may be what hangs: give sync five seconds, not more */
		if (!p) {
			sync();
			_exit(0);
		}
		for (i = 0; i < 50 && p > 0 && waitpid(p, NULL, WNOHANG) == 0; i++)
			usleep(100000);
		reboot(RB_AUTOBOOT);
		sleep(30);
	}
	say("<5>kone-jaga: sistem melapor hidup, penjaga dilepas\n");
	return 0;
}
