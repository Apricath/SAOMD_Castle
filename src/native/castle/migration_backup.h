// Preserve each distinct legacy snapshot before the first V4 write. A failed
// backup blocks migration; retries must compare existing bytes, not overwrite.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
static int castle_backup_legacy(const char *path,const void *data,size_t size){
 if(!data||size<8)return 0;
 uint32_t version;memcpy(&version,(const char*)data+4,4);
 if(version!=2&&version!=3)return 0;
 uint64_t hash=UINT64_C(14695981039346656037);
 const unsigned char *bytes=data;
 for(size_t i=0;i<size;i++){hash^=bytes[i];hash*=UINT64_C(1099511628211);}
 char backup[320],temp[336];
 int n=snprintf(backup,sizeof(backup),"%s.v%u-%016llx.bak",path,version,(unsigned long long)hash);
 if(n<0||(size_t)n>=sizeof(backup))return 1;
 FILE *existing=fopen(backup,"rb");
 if(existing){
  unsigned char block[4096];size_t at=0;int fail=0;
  while(at<size){size_t count=size-at;if(count>sizeof(block))count=sizeof(block);
   if(fread(block,1,count,existing)!=count||memcmp(block,bytes+at,count)){fail=1;break;}at+=count;
  }
  if(!fail&&(fgetc(existing)!=EOF||ferror(existing)))fail=1;
  if(fclose(existing))fail=1;
  return fail;
 }
 if(errno!=ENOENT)return 1;
 snprintf(temp,sizeof(temp),"%s.tmp",backup);
 FILE *out=fopen(temp,"wb");if(!out)return 1;
 int fail=fwrite(data,1,size,out)!=size;
 if(fflush(out)||fsync(fileno(out)))fail=1;
 if(fclose(out))fail=1;
 if(!fail&&rename(temp,backup))fail=1;
 if(fail)unlink(temp);
 return fail;
}
