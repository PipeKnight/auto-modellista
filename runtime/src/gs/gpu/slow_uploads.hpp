#pragma once
#include <algorithm>
// Decides when the usual way of uploading has become so slow that another way is needed (see host_uploads in gpu.cpp).
// It counts the time each upload lost against 50 MB/s, whatever its size, and changes over when
// - two or more uploads in a row lost a quarter of a second, or
// - four or more within a second of other time lost half a second, without the longest of them: some uploads can be slow while others stay fast.
// A single long pause of the computer in the middle of an upload looks the same as the fault, so one upload never decides alone. A loss under
// a millisecond counts as normal. Such an upload also ends the row, unless it is so small that it would lose no more with the fault.
struct SlowUploads {
    double lost = 0;                            // in a row
    long uploads = 0;
    double spread = 0, longest = 0, other = 0;  // within a second: lost by all, by the longest, and the time that was not lost
    long slow = 0;
    double most = 0;                            // how near it came to a change (0.25), for the log

    // Takes one upload and the time since the one before it; true when the way should change.
    bool add(double bytes, double seconds, double before) {
        const double loss = seconds - bytes / 50e6;
        other += before;
        if (other > 1) { lost = spread = longest = other = 0; uploads = slow = 0; }
        if (loss < 0.001) {
            other += seconds;
            if (bytes >= 16384) { lost = 0; uploads = 0; }
            return false;
        }
        lost += loss;
        ++uploads;
        spread += loss;
        ++slow;
        longest = std::max(longest, loss);
        const double counts = std::max(uploads >= 2 ? lost : 0.0, slow >= 4 ? (spread - longest) / 2 : 0.0);
        most = std::max(most, counts);
        return counts >= 0.25;
    }
};
