// SPDX-License-Identifier: GPL-2.0
// pilih.c : /init of the dual boot. It starts Android, unless Android asked for the other system right before this restart.
//
// The request is how Android restarted: "reboot pmos". The kernel then ends its log with
//   reboot: Restarting system with command 'pmos'
// and that log (console-ramoops) survives a warm restart; the kernel starts a new one at every boot. So the request
// holds for one boot only: a plain restart, a crash or a power cut always lands in Android again.
// (An earlier version looked for a line in pmsg. On this ROM Android's own log goes there too, about 750 KiB of it
// while shutting down, so the line was never the last thing in it.)
// Nothing here waits, loads a module or opens a block device. What it mounts it takes away again before Android's init runs.
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/mount.h>
#include <sys/stat.h>

#define REQUEST "reboot: Restarting system with command 'pmos'"
#define DIR "/.kone-pilih"
#define MAX (4 << 20)		/* the console log is 2 MiB on this phone */
#define TAIL 4096		/* the restart line is among the last the kernel prints */

static void say(const char *s)
{
	int k = open("/dev/kmsg", O_WRONLY | O_CLOEXEC);

	if (k < 0)
		return;
	if (write(k, s, strlen(s)) < 0)
		;
	close(k);
}

static int asked(void)
{
	char *b = malloc(MAX);
	ssize_t n = 0, r;
	int f, hit = 0;

	if (!b || (mkdir(DIR, 0700) && access(DIR, F_OK)))
		return 0;
	if (!mount("pstore", DIR, "pstore", MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL)) {
		f = open(DIR "/console-ramoops-0", O_RDONLY | O_CLOEXEC);
		if (f >= 0) {
			while (n < MAX && (r = read(f, b + n, MAX - n)) > 0)
				n += r;
			close(f);
			if (n > TAIL) {
				memmove(b, b + n - TAIL, TAIL);
				n = TAIL;
			}
			hit = n > 0 && memmem(b, n, REQUEST, strlen(REQUEST)) != NULL;
		}
		if (umount(DIR))
			umount2(DIR, MNT_DETACH);
	}
	rmdir(DIR);
	free(b);
	return hit;
}

int main(int c, char **v)
{
	static char *other[] = { "sh", "/pmos/init", NULL };

	(void)c;
	if (getpid() == 1 && asked()) {
		if (!access("/pmos/init", R_OK) && !access("/pmos/busybox", X_OK)) {
			say("<5>kone-pilih: the other system was asked for, this boot only\n");
			execv("/pmos/busybox", other);
		}
		say("<3>kone-pilih: the other system is not here, starting Android\n");
	}
	execv("/init.ksu", v);		/* the root tool's init: it loads its module and starts /init.real */
	execv("/init.real", v);
	execv("/system/bin/init", v);
	say("<0>kone-pilih: no init to start\n");
	return 1;
}
