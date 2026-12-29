/* buka PAYLOAD.xz RECIPE : rebuild the partition images from one solid xz stream. Runs in the recovery.
 * The stream holds the content before it was compressed; the recipe says how each image is made of it:
 *   out FILE        start a file           raw N    copy N bytes        zero N   N zero bytes
 *   dir DIR         make a directory       lz4 N    N bytes as a legacy LZ4 frame, 8 MiB blocks, level 12
 *   skip N          drop N bytes of padding
 * The caller compares every image with its SHA-256 before anything is written to a partition. */
#include <errno.h>
#include <lzma.h>
#include <lz4hc.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#define CH (8u << 20)
#define NT 4 /* the blocks of a frame do not depend on each other */
static lzma_stream s = LZMA_STREAM_INIT; static FILE *in, *out; static uint8_t ib[1 << 18], *b;
static struct job { uint8_t *in, *out; int n, m; } J[NT]; static unsigned long long got;
static void die(const char *m) { fprintf(stderr, "buka: %s (after %llu bytes): %s\n", m, got, strerror(errno)); exit(1); }
static void rd(uint8_t *p, size_t n)
{
	s.next_out = p; s.avail_out = n;
	while (s.avail_out) {
		if (!s.avail_in && !feof(in)) { s.next_in = ib; s.avail_in = fread(ib, 1, sizeof(ib), in); if (ferror(in)) die("read"); }
		lzma_ret r = lzma_code(&s, feof(in) ? LZMA_FINISH : LZMA_RUN);
		if (r == LZMA_STREAM_END) { if (s.avail_out) die("payload too short"); break; }
		if (r != LZMA_OK) { fprintf(stderr, "xz %d\n", r); die("payload damaged"); }
	}
	got += n;
}
static void wr(const void *p, size_t n) { if (!out || fwrite(p, 1, n, out) != n) die("write"); }
static void *pack(void *p) { struct job *j = p; j->m = LZ4_compress_HC((char *)j->in, (char *)j->out, j->n, LZ4_compressBound(CH), 12); return NULL; }
static void done(void) { if (out && fclose(out)) die("close"); out = NULL; }
int main(int c, char **v)
{
	char l[600], op[8], a[512]; FILE *r;
	if (c != 3 || !(in = fopen(v[1], "rb")) || !(r = fopen(v[2], "r"))) die("usage: buka PAYLOAD RECIPE");
	for (int i = 0; i < NT; i++) if (!(J[i].in = malloc(CH)) || !(J[i].out = malloc(LZ4_compressBound(CH)))) die("memory");
	b = J[0].in;
	if (lzma_stream_decoder(&s, UINT64_MAX, 0) != LZMA_OK) die("xz init");
	while (fgets(l, sizeof(l), r)) {
		if (sscanf(l, "%7s %511s", op, a) != 2) die("recipe");
		unsigned long long n = strtoull(a, NULL, 10);
		if (!strcmp(op, "out")) { done(); if (!(out = fopen(a, "wb"))) die(a); chmod(a, 0644); }
		else if (!strcmp(op, "dir")) { if (mkdir(a, 0755) && errno != EEXIST) die(a); chmod(a, 0755); }
		else if (!strcmp(op, "lz4")) {
			wr("\x02\x21\x4c\x18", 4);
			while (n) {
				pthread_t t[NT]; int c = 0, own[NT];
				for (; n && c < NT; c++) { J[c].n = n > CH ? CH : n; rd(J[c].in, J[c].n); n -= J[c].n; }
				for (int i = 1; i < c; i++) own[i] = !pthread_create(&t[i], NULL, pack, &J[i]);
				pack(&J[0]);
				for (int i = 1; i < c; i++) if (own[i]) pthread_join(t[i], NULL); else pack(&J[i]);
				for (int i = 0; i < c; i++) {
					int m = J[i].m; if (m <= 0) die("lz4");
					uint8_t h[4] = { m, m >> 8, m >> 16, m >> 24 }; wr(h, 4); wr(J[i].out, m);
				}
			}
		} else {
			int w = !strcmp(op, "raw") ? 1 : !strcmp(op, "skip") ? 0 : !strcmp(op, "zero") ? 2 : -1; if (w < 0) die(op);
			if (w == 2) memset(b, 0, CH);
			while (n) { size_t k = n > CH ? CH : n; if (w != 2) rd(b, k); if (w) wr(b, k); n -= k; }
		}
	}
	done(); return 0;
}
