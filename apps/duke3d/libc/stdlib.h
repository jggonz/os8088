#ifndef _STDLIB_H
#define _STDLIB_H
#include <stddef.h>
#include <stdint.h>

#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1
#define RAND_MAX 32767
#ifndef alloca
#define alloca __builtin_alloca
#endif

int rand(void);
void srand(unsigned int seed);

void *malloc(size_t size);
void *calloc(size_t nmemb, size_t size);
void *realloc(void *ptr, size_t size);
void free(void *ptr);

int atoi(const char *s);
long atol(const char *s);
double atof(const char *s);
double strtod(const char *nptr, char **endptr);
long strtol(const char *nptr, char **endptr, int base);
unsigned long strtoul(const char *nptr, char **endptr, int base);
int abs(int n);
long labs(long n);
void qsort(void *base, size_t nmemb, size_t size,
           int (*compar)(const void *, const void *));
char *getenv(const char *name);
int system(const char *cmd);
void exit(int status);
void abort(void);
int atexit(void (*fn)(void));
#endif
