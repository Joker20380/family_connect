#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stddef.h>

int strv_extend_with_size(char ***values, size_t *size, const char *value) {
    int (*original)(char ***, size_t *, const char *) = dlsym(RTLD_NEXT, "strv_extend_with_size");
    fprintf(stderr, "PROPERTY_ARGUMENT=%s\n", value);
    return original(values, size, value);
}
