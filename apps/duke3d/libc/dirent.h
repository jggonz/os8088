#ifndef _DIRENT_H
#define _DIRENT_H
#include <stdint.h>

struct dirent {
    uint8_t d_namlen;
    char    d_name[256];
};

typedef struct _OS88_DIR DIR;

DIR *opendir(const char *name);
struct dirent *readdir(DIR *dirp);
int closedir(DIR *dirp);
#endif
