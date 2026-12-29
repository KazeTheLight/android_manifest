#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>
#include <fcntl.h>
int main(void){ char *d[]={"/proc","/sys","/dev","/tmp","/mnt","/mnt/system"}; for(int i=0;i<6;i++) mkdir(d[i],0755);
 mount("p","/proc","proc",0,0); mount("s","/sys","sysfs",0,0); mount("t","/dev","tmpfs",0,"mode=755"); mount("t","/tmp","tmpfs",0,0);
 mknod("/dev/console",S_IFCHR|0600,makedev(5,1)); mknod("/dev/null",S_IFCHR|0666,makedev(1,3)); mknod("/dev/urandom",S_IFCHR|0666,makedev(1,9));
 int f=open("/dev/console",O_RDWR); dup2(f,0); dup2(f,1); dup2(f,2); char *a[]={"/system/bin/sh","/uji.sh",0}; char *e[]={"PATH=/fake:/system/bin",0}; execve(a[0],a,e); return 1; }