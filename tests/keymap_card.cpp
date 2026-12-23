#include "keymap.hpp"

#include <SDL.h>

#include <cstdio>
#include <string>

namespace {

int failures = 0;

void check(bool ok, const char *what) {
    if (!ok) {
        std::fprintf(stderr, "FAIL: %s\n", what);
        ++failures;
    }
}

bool has(const std::string &text, const char *part) { return text.find(part) != std::string::npos; }

}  // namespace

int main() {
    keymap::Config config = keymap::defaults();
    config.inputs[keymap::Cross] = {SDL_SCANCODE_Z};
    config.inputs[keymap::Square] = {SDL_SCANCODE_B};

    const std::string racing = keymap::card_text(config, true);
    check(has(racing, "RACING CONTROLS"), "Auto Modellista card has racing section");
    check(has(racing, "Accelerate | Cross | Z"), "Auto Modellista card reads remapped accelerate key");
    check(has(racing, "Brake | Square | B"), "Auto Modellista card reads remapped brake key");
    check(has(racing, "Steering | Left stick / D-pad"), "Auto Modellista card identifies both steering controls");
    check(has(racing, "ENHANCED SHORTCUTS"), "Auto Modellista card has shortcut section");
    check(has(racing, "F10 Enhanced settings"), "Auto Modellista card lists enhanced settings");
    check(!has(racing, "Roll") && !has(racing, "Rage") && !has(racing, "magic") && !has(racing, "attack"),
          "Auto Modellista card has no action-game terminology");

    const std::string generic = keymap::card_text(config);
    check(has(generic, "Roll (evade)"), "generic card remains unchanged");

    std::string text = keymap::default_file_text() + "# user note\n";
    std::vector<std::string> problems;
    std::vector<int> changed;
    std::string message;
    check(keymap::assign_pad(config, keymap::Cross, SDL_CONTROLLER_BUTTON_X, changed, message) && changed.size() == 2,
          "pad X assigned to Cross swaps the displaced action");
    for (int a : changed) text = keymap::with_pad(text, config, a);
    auto loaded = keymap::defaults();
    keymap::parse(text, loaded, problems);
    check(problems.empty() && loaded.pad[keymap::Cross] == SDL_CONTROLLER_BUTTON_X &&
          loaded.pad[keymap::Square] == SDL_CONTROLLER_BUTTON_A && has(text, "# user note"),
          "controller remap round trips without replacing other lines");
    check(loaded.inputs[keymap::Cross] == keymap::defaults().inputs[keymap::Cross] &&
          has(keymap::card_text(loaded, true), "Keypad Enter | x"), "changed pad leaves keyboard bindings intact and updates the card");
    keymap::parse("pad_cross = guide\npad_start = bogus\npad_left_up = x\n", loaded, problems);
    check(problems.size() == 3 && loaded.pad[keymap::Cross] == SDL_CONTROLLER_BUTTON_X,
          "invalid or reserved bindings do not displace a valid mapping");
    keymap::parse("pad_cross = none\n", loaded, problems);
    check(problems.size() == 3 && loaded.pad[keymap::Cross] == SDL_CONTROLLER_BUTTON_INVALID &&
          has(keymap::with_pad(text, loaded, keymap::Cross), "pad_cross = none"),
          "unbound controller button persists as none");
    keymap::restore_default_inputs(loaded, changed);
    check(loaded.pad[keymap::Cross] == SDL_CONTROLLER_BUTTON_A && loaded.pad[keymap::Square] == SDL_CONTROLLER_BUTTON_X,
          "reset restores default pad buttons");
    problems.clear();
    text = keymap::with_headroom(keymap::with_headroom(text, 3), 9);
    keymap::parse(text, loaded, problems);
    check(problems.empty() && loaded.headroom_db == 9 && !has(text, "mix_headroom_db = 3") && has(text, "# user note"),
          "headroom change replaces the old value without altering user notes");
    keymap::parse("mix_headroom_db = -3\nmix_headroom_db = 13\n", loaded, problems);
    check(problems.size() == 2 && loaded.headroom_db == 9, "invalid headroom cannot boost or replace the last valid value");
    return failures ? 1 : 0;
}
