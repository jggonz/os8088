#ifndef OS88_SDL_H
#define OS88_SDL_H
#include <stdint.h>

typedef uint8_t  Uint8;
typedef uint16_t Uint16;
typedef uint32_t Uint32;
typedef int8_t   Sint8;
typedef int16_t  Sint16;
typedef int32_t  Sint32;

typedef struct {
    Uint8 r, g, b, unused;
} SDL_Color;

typedef struct {
    int16_t x, y;
    uint16_t w, h;
} SDL_Rect;

typedef struct {
    int w, h;
    void *pixels;
} SDL_Surface;

typedef enum {
    SDL_GRAB_QUERY = -1,
    SDL_GRAB_OFF = 0,
    SDL_GRAB_ON = 1
} SDL_GrabMode;

#define SDL_INIT_VIDEO 0x00000020u

SDL_GrabMode SDL_WM_GrabInput(SDL_GrabMode mode);
int SDL_ShowCursor(int toggle);
void SDL_QuitSubSystem(Uint32 flags);
void SDL_Quit(void);

#endif
