// SPDX-License-Identifier: GPL-2.0
// lpmap.c SUPER SLOT NAME [map] : find a logical partition in the metadata of "super".
// Prints its size and table. With "map" it also makes a device-mapper device for it and prints the path.
// The metadata itself is only read, never written, so partitions keep their size.
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>
#include <linux/dm-ioctl.h>
#include <linux/fs.h>

static int die(const char *s) { fprintf(stderr, "lpmap: %s%s%s\n", s, errno ? ": " : "", errno ? strerror(errno) : ""); exit(1); }

/* SHA-256, for the checksums of the metadata */
static const uint32_t K[64] = {
0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
#define ROR(x, n) ((x) >> (n) | (x) << (32 - (n)))
static void sha256(const uint8_t *p, size_t n, uint8_t out[32])
{
	uint32_t h[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19}, w[64], v[8];
	size_t len = (n + 9 + 63) / 64 * 64; uint8_t *b = calloc(1, len);
	if (!b) die("memory");
	memcpy(b, p, n); b[n] = 0x80;
	for (int i = 0; i < 8; i++) b[len - 1 - i] = (uint64_t)n * 8 >> (8 * i);
	for (size_t o = 0; o < len; o += 64) {
		for (int i = 0; i < 16; i++) w[i] = b[o+4*i] << 24 | b[o+4*i+1] << 16 | b[o+4*i+2] << 8 | b[o+4*i+3];
		for (int i = 16; i < 64; i++) w[i] = w[i-16] + w[i-7] + (ROR(w[i-15],7) ^ ROR(w[i-15],18) ^ w[i-15] >> 3) + (ROR(w[i-2],17) ^ ROR(w[i-2],19) ^ w[i-2] >> 10);
		memcpy(v, h, 32);
		for (int i = 0; i < 64; i++) {
			uint32_t a = v[7] + (ROR(v[4],6) ^ ROR(v[4],11) ^ ROR(v[4],25)) + ((v[4] & v[5]) ^ (~v[4] & v[6])) + K[i] + w[i];
			uint32_t c = (ROR(v[0],2) ^ ROR(v[0],13) ^ ROR(v[0],22)) + ((v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]));
			memmove(v + 1, v, 28); v[4] += a; v[0] = a + c;
		}
		for (int i = 0; i < 8; i++) h[i] += v[i];
	}
	for (int i = 0; i < 32; i++) out[i] = h[i / 4] >> (24 - 8 * (i % 4));
	free(b);
}

struct geometry { uint32_t magic, size; uint8_t sum[32]; uint32_t max, slots, block; } __attribute__((packed));
struct table { uint32_t offset, num, entry; } __attribute__((packed));
struct header { uint32_t magic; uint16_t major, minor; uint32_t size; uint8_t sum[32]; uint32_t tsize; uint8_t tsum[32]; struct table part, ext, group, dev; } __attribute__((packed));
struct part { char name[36]; uint32_t attr, first, num, group; } __attribute__((packed));
struct extent { uint64_t sectors; uint32_t type; uint64_t data; uint32_t source; } __attribute__((packed));

static uint8_t *get(int f, uint64_t off, size_t n) { uint8_t *b = malloc(n); if (!b || pread(f, b, n, off) != (ssize_t)n) die("read super"); return b; }
static int sumok(uint8_t *b, size_t n, size_t at) { uint8_t want[32], is[32]; memcpy(want, b + at, 32); memset(b + at, 0, 32); sha256(b, n, is); memcpy(b + at, want, 32); return !memcmp(want, is, 32); }

static int ctl; static char dmname[64];
static void dm(unsigned long cmd, struct dm_ioctl *d, const char *what)
{
	d->version[0] = 4; d->data_size = 16384; d->data_start = sizeof(*d); strncpy(d->name, dmname, sizeof(d->name) - 1);
	if (ioctl(ctl, cmd, d)) die(what);
}

int main(int c, char **v)
{
	if (c < 4 || strlen(v[3]) > 36) die("usage: lpmap SUPER SLOT NAME [map]");
	int f = open(v[1], O_RDONLY), slot = atoi(v[2]), map = c > 4 && !strcmp(v[4], "map"); struct stat st; char want[37] = {0};
	if (f < 0) die(v[1]);
	fstat(f, &st); strncpy(want, v[3], 36);
	struct geometry *g = NULL;
	for (int i = 1; i <= 2 && !g; i++) { uint8_t *b = get(f, 4096 * i, 4096); struct geometry *x = (void *)b; if (x->magic == 0x616c4467 && x->size >= sizeof(*x) && x->size <= 4096 && sumok(b, x->size, 8)) g = x; }
	if (!g || slot < 0 || (uint32_t)slot >= g->slots || g->max > 1 << 20) die("no valid geometry");
	struct header *h = NULL; uint8_t *t = NULL;
	for (int i = 0; i < 2 && !t; i++) {	/* primary, then backup */
		uint8_t *b = get(f, 4096 * 3 + (uint64_t)g->max * (slot + i * g->slots), g->max); h = (void *)b;
		if (h->magic != 0x414c5030 || h->major != 10 || h->size < sizeof(*h) || h->size > 4096 || (uint64_t)h->size + h->tsize > g->max || !sumok(b, h->size, 12)) continue;
		uint8_t s[32]; sha256(b + h->size, h->tsize, s); if (!memcmp(s, h->tsum, 32)) t = b + h->size;
	}
	if (!t) die("no valid metadata");
	if (h->part.entry != sizeof(struct part) || h->ext.entry != sizeof(struct extent) || h->part.offset + (uint64_t)h->part.num * h->part.entry > h->tsize || h->ext.offset + (uint64_t)h->ext.num * h->ext.entry > h->tsize) die("unknown metadata layout");
	struct part *p = (void *)(t + h->part.offset), *me = NULL; struct extent *e = (void *)(t + h->ext.offset);
	for (uint32_t i = 0; i < h->part.num; i++) if (!strncmp(p[i].name, want, 36)) me = &p[i];
	errno = 0; if (!me || !me->num || (uint64_t)me->first + me->num > h->ext.num) die("partition not found or empty");
	struct dm_ioctl *d = calloc(1, 16384); char *q = (char *)(d + 1), *end = (char *)d + 16384; uint64_t at = 0;
	for (uint32_t i = 0; i < me->num; i++) {
		struct extent *x = &e[me->first + i]; if (x->type || x->source) die("extent is not plain storage in super");
		struct dm_target_spec *s = (void *)q; if (q + sizeof(*s) + 64 > end) die("too many extents");
		s->sector_start = at; s->length = x->sectors; strcpy(s->target_type, "linear");
		int n = snprintf(q + sizeof(*s), 64, "%u:%u %llu", major(st.st_rdev), minor(st.st_rdev), (unsigned long long)x->data) + 1; n = (n + 7) & ~7; s->next = sizeof(*s) + n; q += s->next;
		printf("%llu-%llu: linear %llu\n", (unsigned long long)at, (unsigned long long)(at + x->sectors), (unsigned long long)x->data); at += x->sectors;
	}
	printf("size %llu\n", (unsigned long long)at * 512);
	if (!map) return 0;
	snprintf(dmname, sizeof(dmname), "kone_%s", want); if ((ctl = open("/dev/device-mapper", O_RDWR)) < 0 && (ctl = open("/dev/mapper/control", O_RDWR)) < 0) die("device-mapper");
	struct dm_ioctl *n = calloc(1, 16384);
	n->version[0] = 4; n->data_size = 16384; n->data_start = sizeof(*n); strcpy(n->name, dmname); ioctl(ctl, DM_DEV_REMOVE, n); memset(n, 0, 16384); errno = 0;	/* left over from an earlier try */
	dm(DM_DEV_CREATE, n, "create"); dev_t dev = n->dev; d->target_count = me->num; dm(DM_TABLE_LOAD, d, "load table"); memset(n, 0, 16384); dm(DM_DEV_SUSPEND, n, "resume");
	char path[128]; snprintf(path, sizeof(path), "/tmp/%s", dmname); unlink(path); if (mknod(path, S_IFBLK | 0600, makedev(major(dev), minor(dev)))) die("mknod");
	printf("device %s\n", path); return 0;
}
