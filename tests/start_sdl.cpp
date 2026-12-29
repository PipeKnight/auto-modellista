// The program starts without a usable sound driver, and still refuses to start without a picture (no game data, no display needed).
#define SDL_MAIN_HANDLED
#include "start_sdl.hpp"
#include <cstdio>

static int g_failed = 0;
static void expect(bool good, const char *what) {
    std::printf("%s %s\n", good ? "ok  " : "FAIL", what);
    g_failed += !good;
}

int main() {
    SDL_SetMainReady();
    SDL_setenv("SDL_VIDEODRIVER", "dummy", 1);
    SDL_setenv("SDL_AUDIODRIVER", "dummy", 1);
    expect(start_sdl() && SDL_WasInit(SDL_INIT_VIDEO) && SDL_WasInit(SDL_INIT_AUDIO) && SDL_WasInit(SDL_INIT_GAMECONTROLLER), "picture, sound and controllers start");
    SDL_Quit();

    SDL_setenv("SDL_AUDIODRIVER", "no-such-driver", 1);
    expect(start_sdl(), "an unknown sound driver does not stop the start");
    expect(SDL_WasInit(SDL_INIT_VIDEO) && SDL_WasInit(SDL_INIT_GAMECONTROLLER) && !SDL_WasInit(SDL_INIT_AUDIO), "picture and controllers work without it");
    SDL_AudioSpec want{}, have{};
    want.freq = 48000, want.format = AUDIO_S16SYS, want.channels = 2, want.samples = 1024;
    want.callback = [](void *, Uint8 *, int) {};
    expect(SDL_OpenAudioDevice(nullptr, 0, &want, &have, 0) == 0, "then no sound device opens, which the window already handles");
    SDL_Quit();

    SDL_setenv("SDL_VIDEODRIVER", "no-such-driver", 1);
    SDL_setenv("SDL_AUDIODRIVER", "dummy", 1);
    expect(!start_sdl(), "an unknown picture driver is still an error");
    SDL_Quit();
    return g_failed != 0;
}
