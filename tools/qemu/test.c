#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/wait.h>
#define A 0x77
#define SET_NAME _IOW(A,1,char[256])
#define GET_NAME _IOR(A,2,char[256])
#define SET_SIZE _IOW(A,3,size_t)
#define GET_SIZE _IO(A,4)
#define SET_PROT _IOW(A,5,unsigned long)
struct pin { unsigned off,len; };
#define PIN _IOW(A,7,struct pin)
#define UNPIN _IOW(A,8,struct pin)
#define CK(c,n) do{int ok_=!!(c);printf("ASHMEM %s %s errno=%d\n",n,ok_?"OK":"FAIL",ok_?0:errno);bad|=!ok_;}while(0)
int main(void){
  int bad=0,fd=open("/dev/ashmem",O_RDWR|O_CLOEXEC); CK(fd>=0,"open"); if(fd<0) return 1;
  char n[256]="klee-test",g[256]={0}; size_t sz=1<<20;
  CK(!ioctl(fd,SET_NAME,n),"set_name"); CK(!ioctl(fd,SET_SIZE,sz),"set_size");
  CK(ioctl(fd,GET_SIZE,0)==(int)sz,"get_size"); CK(!ioctl(fd,GET_NAME,g)&&!strcmp(g,n),"get_name");
  char*p=mmap(0,sz,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0); CK(p!=MAP_FAILED,"mmap"); if(p==MAP_FAILED) return 1;
  memset(p,0x5a,sz);
  pid_t c=fork(); if(!c){char*q=mmap(0,sz,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0); if(q==MAP_FAILED||q[sz-1]!=0x5a)_exit(1); q[0]=0x33;_exit(0);}
  int st=1; waitpid(c,&st,0); CK(st==0&&p[0]==0x33,"share_across_fork");
  struct { unsigned o,l; } V[]={{0,0},{0,4096},{0,1<<20},{4096,4096},{4096,0}};
  printf("ASHMEM ioctl pin=%lx unpin=%lx size=%d page=%ld\n",(unsigned long)PIN,(unsigned long)UNPIN,ioctl(fd,GET_SIZE,0),sysconf(_SC_PAGESIZE));
  for(int i=0;i<5;i++){ struct pin r={V[i].o,V[i].l}; char nm[64]; int x;
    errno=0; x=ioctl(fd,UNPIN,&r); sprintf(nm,"unpin(%u,%u)=%d",r.off,r.len,x); CK(x==0,nm);
    errno=0; x=ioctl(fd,_IO(A,9),&r); sprintf(nm,"status_unpinned=%d",x); CK(x==0,nm);
    errno=0; x=ioctl(fd,PIN,&r); sprintf(nm,"pin(%u,%u)=%d",r.off,r.len,x); CK(x==0,nm);
    errno=0; x=ioctl(fd,_IO(A,9),&r); sprintf(nm,"status_pinned=%d",x); CK(x==1,nm); }
  { struct pin r={1,4096}; CK(ioctl(fd,UNPIN,&r)<0&&errno==EINVAL,"unaligned_rejected"); }
  CK(!ioctl(fd,SET_PROT,(unsigned long)PROT_READ),"set_prot");
  CK(mmap(0,sz,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0)==MAP_FAILED,"readonly_enforced");
  return bad; }
