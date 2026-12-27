#pragma once

// How to leave the game: a full screen has no title bar, and most games never say it. The window shows this note once per start.
namespace start_hint {

inline constexpr const char *kText = "F1: menu and quit";
inline constexpr unsigned kMilliseconds = 5000;
inline constexpr int kPictures = 50;  // a second of pictures first: a window that has just gone to full screen may not be visible yet

class Hint {
    int pictures_ = 0;
    bool over_ = false;

public:
    // Called for every picture. True once: show the note now. It waits while another note is up. A player who has opened the menu knows it.
    bool due(bool wanted, bool menu_open, bool other_note) {
        if (over_) return false;
        if (!wanted || menu_open) {
            over_ = true;
            return false;
        }
        if (pictures_ < kPictures) ++pictures_;
        if (pictures_ < kPictures || other_note) return false;
        return over_ = true;
    }
};

}  // namespace start_hint
