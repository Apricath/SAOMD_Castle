#include "profile.h"
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <errno.h>
#ifdef _WIN32
#include <io.h>
#define sync_file _commit
#define file_no _fileno
#include <windows.h>
#else
#include <unistd.h>
#define sync_file fsync
#define file_no fileno
#endif
static int text_valid(const char*s,size_t capacity,int name){
 size_t n=0;while(n<capacity&&s[n])n++;
 if(n==capacity||(name&&!n))return 0;
 for(size_t i=0;i<n;){
  unsigned c=(unsigned char)s[i++],count=0,min=0;
  if(c<128){if((c<32&&(name||(c!=10&&c!=13&&c!=9)))||c==127)return 0;continue;}
  if(c>=0xc2&&c<=0xdf){count=1;min=0x80;c&=31;}
  else if(c>=0xe0&&c<=0xef){count=2;min=0x800;c&=15;}
  else if(c>=0xf0&&c<=0xf4){count=3;min=0x10000;c&=7;}
  else return 0;
  if(i+count>n)return 0;
  while(count--){unsigned b=(unsigned char)s[i++];if((b&0xc0)!=0x80)return 0;c=(c<<6)|(b&63);}
  if(c<min||c>0x10ffff||(c>=0xd800&&c<=0xdfff))return 0;
 }
 return 1;
}
int profile_valid(const OfflineProfile*p){return p&&text_valid(p->name,sizeof(p->name),1)&&text_valid(p->comment,sizeof(p->comment),0);}
static uint32_t checksum(const void*p,size_t n){const unsigned char*b=p;uint32_t h=2166136261u;while(n--)h=(h^*b++)*16777619u;return h;}
int profile_load(const char*path,OfflineProfile*out){
 FILE*f=fopen(path,"rb");if(!f)return errno==ENOENT?0:-1;
 uint32_t header[3];OfflineProfile p;
 int good=fread(header,1,sizeof(header),f)==sizeof(header)&&fread(&p,1,sizeof(p),f)==sizeof(p);
 if(good)good=fgetc(f)==EOF&&!ferror(f)&&header[0]==0x3650464f&&header[1]==1&&header[2]==checksum(&p,sizeof(p))&&profile_valid(&p);
 fclose(f);if(!good)return -1;*out=p;return 1;
}
int profile_store(const char*path,const OfflineProfile*p){
 if(!profile_valid(p))return -1;
 char temp[512];if(snprintf(temp,sizeof(temp),"%s.tmp",path)>=(int)sizeof(temp))return -1;
 uint32_t header[]={0x3650464f,1,checksum(p,sizeof(*p))};FILE*f=fopen(temp,"wb");if(!f)return -1;
 int bad=fwrite(header,1,sizeof(header),f)!=sizeof(header)||fwrite(p,1,sizeof(*p),f)!=sizeof(*p);
 if(fflush(f)||sync_file(file_no(f)))bad=1;
 if(fclose(f))bad=1;
#ifdef _WIN32
 if(!bad&&!MoveFileExA(temp,path,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH))bad=1;
#else
 if(!bad&&rename(temp,path))bad=1;
#endif
 if(bad)remove(temp);
 return bad?-1:0;
}
