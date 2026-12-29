#pragma once
#include <SDL.h>
#include <cstdio>

// SDL's picture, sound and controllers, in the order of a single SDL_Init. Only a missing picture is an error. Without a usable sound driver
// (no sound system, or an SDL_AUDIODRIVER this SDL does not know) a single SDL_Init fails as a whole; here the game starts without sound.
inline bool start_sdl() {
    if (SDL_Init(SDL_INIT_VIDEO) != 0) {
        std::fprintf(stderr, "SDL: %s\n", SDL_GetError());
        return false;
    }
    if (SDL_InitSubSystem(SDL_INIT_AUDIO) != 0) std::fprintf(stderr, "[audio] no sound driver, going on without sound: %s\n", SDL_GetError());
    if (SDL_InitSubSystem(SDL_INIT_GAMECONTROLLER) != 0) {
        std::fprintf(stderr, "SDL: %s\n", SDL_GetError());
        SDL_Quit();
        return false;
    }
    return true;
}
