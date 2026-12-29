// data.c: open an Android style /data: dm-default-key below f2fs with fscrypt v2 (IV_INO_LBLK_64)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <linux/dm-ioctl.h>
#include <linux/fscrypt.h>
#include <linux/fs.h>
#define N 24
static void die(const char *s){ printf("@@DATA FAIL %s: %s\n",s,strerror(errno)); fflush(stdout); exit(1); }
static void fill(unsigned char *b,int n,unsigned s){ for(int i=0;i<n;i++){ s=s*1103515245u+12345u; b[i]=s>>16; } }
static int c;
static void dm(unsigned long cmd,struct dm_ioctl *d,const char *n){ d->version[0]=4; d->data_size=16384; d->data_start=sizeof(*d); strcpy(d->name,"userdata"); if(ioctl(c,cmd,d)) die(n); }
int main(int a,char **v){
	const char *dev=v[1],*mode=v[2]; unsigned long long sz; int f=open(dev,O_RDONLY); if(f<0||ioctl(f,BLKGETSIZE64,&sz)) die(dev); close(f);
	if((c=open("/dev/mapper/control",O_RDWR))<0) die("dm control");
	struct dm_ioctl *d=calloc(1,16384); dm(DM_DEV_CREATE,d,"create"); dev_t dv=d->dev;
	memset(d,0,16384); struct dm_target_spec *t=(void*)(d+1); d->target_count=1; t->length=sz/512; strcpy(t->target_type,"default-key");
	char *p=(char*)(t+1); p+=sprintf(p,"aes-xts-plain64 "); for(int i=0;i<64;i++) p+=sprintf(p,"%02x",(i*37+11)&255); sprintf(p," 0 %s 0 3 allow_discards sector_size:4096 iv_large_sectors",dev);
	dm(DM_TABLE_LOAD,d,"table default-key"); memset(d,0,16384); dm(DM_DEV_SUSPEND,d,"resume");
	mknod("/dev/dmdata",S_IFBLK|0600,makedev(major(dv),minor(dv)));
	if(!strcmp(mode,"create")){ int i=open("/dev/sdb",O_RDONLY),o=open("/dev/dmdata",O_WRONLY); if(i<0||o<0) die("sdb"); char *b=malloc(1<<20); long n; while((n=read(i,b,1<<20))>0) if(write(o,b,n)!=n) die("copy fs"); fsync(o); close(i); close(o); }
	mkdir("/data",0755); const char *opt="fsync_mode=nobarrier,noflush_merge,discard,reserve_root=1024,resgid=1065,gc_merge,atgc,age_extent_cache,inlinecrypt,checkpoint_merge";
	if(mount("/dev/dmdata","/data","f2fs",MS_NOATIME|MS_NOSUID|MS_NODEV,opt)) die("mount f2fs");
	printf("@@DATA mount ok\n");
	struct { struct fscrypt_add_key_arg k; unsigned char raw[64]; } K; memset(&K,0,sizeof(K)); K.k.key_spec.type=FSCRYPT_KEY_SPEC_TYPE_IDENTIFIER; K.k.raw_size=64; for(int i=0;i<64;i++) K.raw[i]=i*91+7;
	f=open("/data",O_RDONLY); if(ioctl(f,FS_IOC_ADD_ENCRYPTION_KEY,&K)) die("add key");
	if(!strcmp(mode,"create")){ if(mkdir("/data/secret",0700)) die("mkdir"); struct fscrypt_policy_v2 q; memset(&q,0,sizeof(q)); q.version=2; q.contents_encryption_mode=FSCRYPT_MODE_AES_256_XTS; q.filenames_encryption_mode=FSCRYPT_MODE_AES_256_CTS; q.flags=FSCRYPT_POLICY_FLAGS_PAD_16|FSCRYPT_POLICY_FLAG_IV_INO_LBLK_64; memcpy(q.master_key_identifier,K.k.key_spec.u.identifier,16);
		int g=open("/data/secret",O_RDONLY); if(ioctl(g,FS_IOC_SET_ENCRYPTION_POLICY,&q)) die("policy"); close(g); }
	static unsigned char x[700000],y[700000]; char n[80]; int cek=0;
	int gen=atoi(v[3]); // files of generation 0..gen-1 must exist; write generation gen when asked
	for(int g=0;g<gen;g++) for(int i=0;i<N;i++){ int L=1000+i*29000; sprintf(n,"/data/secret/file-gen%d-number%d.bin",g,i); int h=open(n,O_RDONLY); if(h<0) die(n); int r=0,q; while((q=read(h,y+r,sizeof(y)-r))>0) r+=q; close(h); fill(x,L,g*1000+i+1); if(r!=L||memcmp(x,y,L)){ printf("@@DATA FAIL content %s %d/%d\n",n,r,L); return 1; } cek++; }
	printf("@@DATA read %d files\n",cek);
	for(int i=0;i<N;i++){ int L=1000+i*29000; sprintf(n,"/data/secret/file-gen%d-number%d.bin",gen,i); int h=open(n,O_CREAT|O_WRONLY|O_TRUNC,0600); fill(x,L,gen*1000+i+1); if(h<0||write(h,x,L)!=L||fsync(h)) die("write"); close(h); }
	close(f); sync(); if(umount("/data")) die("umount"); printf("@@DATA wrote generation %d and unmounted\n@@DATA PASS\n",gen); return 0;
}
