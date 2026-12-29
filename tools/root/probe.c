#include <linux/types.h>
#define bool _Bool
#include "app_profile.h"
typedef unsigned int u32; 
static long sc(long n,long a,long b,long c,long d){register long x8 asm("x8")=n;register long x0 asm("x0")=a;register long x1 asm("x1")=b;register long x2 asm("x2")=c;register long x3 asm("x3")=d;asm volatile("svc 0":"+r"(x0):"r"(x8),"r"(x1),"r"(x2),"r"(x3):"memory","cc");return x0;}
static void s(const char*p){long n=0;while(p[n])n++;sc(64,1,(long)p,n,0);}
static void num(long v){char b[24];int i=23;b[i]=0;int g=v<0;if(g)v=-v;do{b[--i]='0'+v%10;v/=10;}while(v);if(g)b[--i]='-';s(b+i);s(" ");}

void *memset(void*d,int c,unsigned long n){char*p=d;while(n--)*p++=c;return d;}
static struct app_profile p; static void ids(const char*t){s(t);s("uid ");num(sc(174,0,0,0,0));s("euid ");num(sc(175,0,0,0,0));s("\n");}
static int getfd(void){int fd=-1;sc(142,0xDEADBEEFL,0xCAFEBABEL,0,(long)&fd);return fd;}
static long k(int fd,int n,int dir,void*a){return sc(29,fd,((unsigned long)dir<<30)|('K'<<8)|n,(long)a,0);}
static void child(int use_su){long pid=sc(220,17,0,0,0);if(!pid){sc(147,2000,2000,2000,0);ids(use_su?"@@BEFORE su ":"@@BEFORE ioctl ");
 if(use_su){const char*av[]={"su",0};long r=sc(221,(long)"/system/bin/su",(long)av,0,0);s("@@EXEC failed ");num(r);s("\n");}
 else{int fd=getfd();s("@@GRANT ");num(fd);num(k(fd,1,0,0));s("\n");ids("@@AFTER ioctl ");}
 sc(93,0,0,0,0);}
 int st;sc(260,pid,(long)&st,0,0);s("@@CHILD status ");num(st);s("\n");}
void begin(long*sp){const char*a0=(const char*)sp[1];if(a0[0]=='s'&&a0[1]=='u'){ids("@@SU ");sc(93,0,0,0,0);}
 int fd=getfd();u32 i[4]={0,0,0,0};long r=sc(29,fd,(2UL<<30)|(16<<16)|('K'<<8)|2,(long)i,0);s("@@INFO ");num(r);num(i[0]);s("\n");
 s("@@NO PROFILE YET\n");child(0);
 p.version=KSU_APP_PROFILE_VER;const char*n="com.android.shell";for(int j=0;n[j];j++)p.key[j]=n[j];p.curr_uid=2000;p.allow_su=1;p.rp_config.use_default=1;
 s("@@PROFILE ");num(k(fd,12,1,&p));s("\n");child(0);child(1);sc(93,0,0,0,0);}
__attribute__((naked)) void _start(void){asm("mov x0, sp\n b begin");}
