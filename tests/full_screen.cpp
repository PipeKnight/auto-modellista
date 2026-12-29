// Full screen on X11, no game data: SDL's size of the window must be the size that X really gives it. Run it once under a window manager and once
// on a bare X server (Xvfb): cmake --build build --target ps2fullscreentest
#include "../host/full_screen.hpp"

#include <SDL_syswm.h>

#include <cstdio>
#include <initializer_list>

#if defined(__linux__) && defined(SDL_VIDEO_DRIVER_X11)
namespace {

int g_failed = 0;

void check(SDL_Window *window, const char *what, bool full) {
    for (const Uint32 end = SDL_GetTicks() + 600; SDL_GetTicks() < end; SDL_Delay(5))
        for (SDL_Event e; SDL_PollEvent(&e);) {}
    int w = 0, h = 0, x = 0, y = 0;
    unsigned int rw = 0, rh = 0, border = 0, depth = 0;
    unsigned long root = 0;
    SDL_GetWindowSizeInPixels(window, &w, &h);
    SDL_SysWMinfo info;
    SDL_VERSION(&info.version);
    SDL_GetWindowWMInfo(window, &info);
    void *lib = SDL_LoadObject("libX11.so.6");
    const auto geometry = reinterpret_cast<int (*)(void *, unsigned long, unsigned long *, int *, int *, unsigned *, unsigned *, unsigned *, unsigned *)>(
        SDL_LoadFunction(lib, "XGetGeometry"));
    geometry(info.info.x11.display, info.info.x11.window, &root, &x, &y, &rw, &rh, &border, &depth);
    SDL_Rect all{};
    SDL_GetDisplayBounds(0, &all);
    const bool same = w == static_cast<int>(rw) && h == static_cast<int>(rh), right = full ? w == all.w && h == all.h : w == 960 && h == 720;
    const bool good = same && right && fullscreen::is_on(window) == full;
    std::printf("%s: SDL %dx%d, X %ux%u, %s\n", what, w, h, rw, rh, good ? "ok" : "WRONG");
    if (!good) ++g_failed;
}

}  // namespace

int main() {
    if (SDL_Init(SDL_INIT_VIDEO) != 0 || !SDL_GetCurrentVideoDriver() || SDL_strcmp(SDL_GetCurrentVideoDriver(), "x11")) {
        std::printf("needs SDL's x11 driver\n");
        return 2;
    }
    std::printf("window manager: %s\n", fullscreen::window_manager() ? "yes" : "no");
    const Uint32 flags = SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI;
    for (const bool start : {true, false}) {
        const bool guard = start && fullscreen::needs_guard();
        SDL_Window *window = SDL_CreateWindow("test", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, 960, 720,
                                              flags | (start && !guard ? SDL_WINDOW_FULLSCREEN_DESKTOP : 0u));
        if (guard) fullscreen::set(window, true);
        check(window, start ? "started in full screen" : "started as a window", start);
        for (int i = 0; i < 3; ++i) {
            const bool on = !fullscreen::is_on(window);
            fullscreen::set(window, on);
            check(window, on ? "  switched to full screen" : "  switched back", on);
        }
        fullscreen::set(window, false);
        SDL_DestroyWindow(window);
    }
    SDL_Quit();
    std::printf(g_failed ? "%d WRONG\n" : "full screen: all checks passed\n", g_failed);
    return g_failed != 0;
}
#else
int main() {
    std::printf("only for Linux with X11\n");
    return 2;
}
#endif
