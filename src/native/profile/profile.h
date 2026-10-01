#ifndef OFFLINE_PROFILE_H
#define OFFLINE_PROFILE_H
typedef struct {char name[128];char comment[1024];} OfflineProfile;
/* Missing file: 0; loaded: 1; invalid/unreadable: -1. */
int profile_load(const char *path,OfflineProfile *out);
int profile_store(const char *path,const OfflineProfile *value);
int profile_valid(const OfflineProfile *value);
#endif
