#ifdef _WIN32
#include <io.h>
#define fsync _commit
#endif
#include "castle/migration_backup.h"
int test_backup(const char *path,const void *data,size_t size){return castle_backup_legacy(path,data,size);}
