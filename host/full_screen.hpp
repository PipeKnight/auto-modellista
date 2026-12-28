// Full screen that also works on X11 without a window manager.
//
// SDL asks the window manager for full screen. Where none runs (a bare X server, some small Linux systems and handhelds), nothing happens, but
// SDL reports the size of the display all the same, and the picture is drawn for a window that is larger than the real one: it is cut off.
// There the window becomes a borderless one over the whole display instead. Windows, macOS, Wayland and X11 with a window manager keep SDL's
// own full screen. PS2_FULLSCREEN_GUARD=0 always uses SDL's.
#pragma once

#include <SDL.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace fullscreen {

#ifdef __linux__
// The few calls of Xlib that are needed, loaded at run time: no new dependency for the package.
struct Xlib {
    using Handler = int (*)(void *, void *);
    void *lib = SDL_LoadObject("libX11.so.6");
    void *(*open)(const char *) = nullptr;
    int (*close)(void *) = nullptr;
    unsigned long (*root)(void *) = nullptr;
    unsigned long (*atom)(void *, const char *, int) = nullptr;
    int (*property)(void *, unsigned long, unsigned long, long, long, int, unsigned long, unsigned long *, int *, unsigned long *, unsigned long *,
                    unsigned char **) = nullptr;
    int (*release)(void *) = nullptr;
    int (*sync)(void *, int) = nullptr;
    Handler (*handler)(Handler) = nullptr;

    template <typename F> bool get(F &to, const char *name) { return (to = reinterpret_cast<F>(SDL_LoadFunction(lib, name))) != nullptr; }
    bool load() {
        return lib && get(open, "XOpenDisplay") && get(close, "XCloseDisplay") && get(root, "XDefaultRootWindow") && get(atom, "XInternAtom") &&
               get(property, "XGetWindowProperty") && get(release, "XFree") && get(sync, "XSync") && get(handler, "XSetErrorHandler");
    }
};

inline void *g_asking = nullptr;             // the connection of the question below
inline Xlib::Handler g_others = nullptr;     // SDL's error handler: it keeps getting the errors of every other connection
inline int ignore_own_errors(void *display, void *event) { return display == g_asking || !g_others ? 0 : g_others(display, event); }

// Every window manager names a window of its own on the root window, and that window names itself. After a crash the first name can still be
// there while the window is gone; asking a window that is gone is an X error, which would end the program without the handler.
inline bool window_manager() {
    static Xlib x;
    static const bool loaded = x.load();
    if (!loaded) return true;  // cannot tell: leave it to SDL
    void *display = x.open(nullptr);
    if (!display) return true;
    g_asking = display;
    g_others = x.handler(ignore_own_errors);
    const unsigned long name = x.atom(display, "_NET_SUPPORTING_WM_CHECK", 0);
    const auto named_by = [&](unsigned long window) {
        unsigned long type = 0, count = 0, left = 0, value = 0;
        int format = 0;
        unsigned char *data = nullptr;
        if (x.property(display, window, name, 0, 1, 0, 33 /* XA_WINDOW */, &type, &format, &count, &left, &data) == 0 && data && count == 1 && format == 32)
            std::memcpy(&value, data, sizeof value);
        if (data) x.release(data);
        return value;
    };
    const unsigned long window = named_by(x.root(display));
    const bool found = window && named_by(window) == window;
    x.sync(display, 0);
    x.handler(g_others);
    x.close(display);
    g_asking = nullptr;
    return found;
}

inline bool needs_guard() {
    const char *driver = SDL_GetCurrentVideoDriver(), *setting = std::getenv("PS2_FULLSCREEN_GUARD");
    return driver && !std::strcmp(driver, "x11") && !(setting && !std::strcmp(setting, "0")) && !window_manager();
}
#else
inline bool needs_guard() { return false; }
#endif

inline bool g_borderless = false;  // the window covers the display without SDL's full screen
inline SDL_Rect g_before{};        // where it was

inline bool is_on(SDL_Window *window) { return g_borderless || (SDL_GetWindowFlags(window) & SDL_WINDOW_FULLSCREEN); }

inline void set(SDL_Window *window, bool on) {
    if (on == is_on(window)) return;
    if (g_borderless) {
        g_borderless = false;
        SDL_SetWindowBordered(window, SDL_TRUE);
        SDL_SetWindowSize(window, g_before.w, g_before.h);
        SDL_SetWindowPosition(window, g_before.x, g_before.y);
        return;
    }
    SDL_Rect all{};
    if (on && needs_guard() && SDL_GetDisplayBounds(SDL_GetWindowDisplayIndex(window), &all) == 0) {
        SDL_GetWindowSize(window, &g_before.w, &g_before.h);
        SDL_GetWindowPosition(window, &g_before.x, &g_before.y);
        g_borderless = true;
        SDL_SetWindowBordered(window, SDL_FALSE);
        SDL_SetWindowSize(window, all.w, all.h);
        SDL_SetWindowPosition(window, all.x, all.y);
        std::fprintf(stderr, "[video] no window manager: full screen as a borderless window of %dx%d\n", all.w, all.h);
        return;
    }
    SDL_SetWindowFullscreen(window, on ? SDL_WINDOW_FULLSCREEN_DESKTOP : 0);
}

}  // namespace fullscreen
