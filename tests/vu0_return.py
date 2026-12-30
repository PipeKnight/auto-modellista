"""Compile a synthetic BAL/JR program, exercise the native return and the bailout."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import am

ROOT = am.ps2nr_sdk.prepare(am.LOCAL / "sdk")
GEN = r'''
#include "recomp/vurecomp_gen.cpp"
int main(int, char **argv) {
    Program p{1, 0, std::vector<std::uint8_t>(4096), 0};
    constexpr unsigned nop = 0x8000033c, upper_nop = 0x2ff;
    auto pair = [&](unsigned pc, unsigned lo, unsigned hi = 0x2ff) {
        std::memcpy(&p.code[pc], &lo, 4);
        std::memcpy(&p.code[pc+4], &hi, 4);
    };
    pair(0, (0x21u << 25) | (15u << 16) | 3);  // BAL vi15, 32
    pair(8, 0x10010005, 0x01e208ea);            // vi1=5; MUL.xyzw vf3,vf1,vf2
    pair(16, 0x10031007, upper_nop | 0x40000000); // vi3=vi2+7 [E]
    pair(24, nop);
    pair(32, 0x10020809, 0x01c20afe);          // vi2=vi1+9; OPMULA.xyz
    pair(40, 0x81e01b7d);                      // SQI vf3, (vi0++)
    pair(48, (0x24u << 25) | (4u << 11));      // JR vi4 (known return or unknown)
    pair(56, 0x10052801);                      // vi5++ in delay slot
    std::string name;
    auto body = generate(p, name);
    if (name.empty() || body.empty()) { std::fprintf(stderr, "BAL/JR left to interpreter\n"); return 1; }
    std::ofstream out(argv[1]);
    out << "#include <ps2/vu_ops.hpp>\n#include <cassert>\n#include <cstdio>\n"
           "namespace ps2::vu { unsigned retries; void vu0_restart(std::uint32_t pc) { assert(!pc); ++retries; }"
           "bool stopped() { return false; } void interpret(int, std::uint32_t) { assert(false); } }\n"
           "using namespace ps2; using namespace ps2::vuops;\n" << body << "\n#define RUN " << name << "\n";
}
'''

EXEC = r'''
int main() {
    Vu0Regs r{};
    r.vf[0].w[3] = 0x3f800000;
    unsigned a[] = {0x3f800000,0x80000000,0x7fffffff,0xff800000};
    unsigned b[] = {0xc0000000,0x7fffffff,0x800000,0x80800000};
    std::memcpy(r.vf[1].w, a, sizeof a);
    std::memcpy(r.vf[2].w, b, sizeof b);
    alignas(16) std::uint8_t mem[4096]{}, blank[4096]{};
    r.vi[4] = 15;
    const Vu0Regs saved = r;
    RUN(r, mem);
    assert(vu::retries == 1 && !std::memcmp(&saved, &r, sizeof r) && !std::memcmp(mem, blank, sizeof mem));
    r.vi[4] = 2;
    RUN(r, mem);
    assert(vu::retries == 1 && r.vi[1] == 5 && r.vi[2] == 14 && r.vi[3] == 21 && r.vi[5] == 1 && r.vi[15] == 2);
    for (unsigned i=0; i<4; ++i) assert(r.vf[3].w[i] == fp::mul(a[i], b[i]));
    for (unsigned i=0; i<3; ++i) assert(r.acc.w[i] == fp::mul(a[(i+1)%3], b[(i+2)%3]));
    assert(!std::memcmp(mem, r.vf[3].w, 16));
    puts("PASS native BAL/JR, delay slots, exact MUL and OPMULA, full memory/register rollback");
}
'''


def main():
    cxx = shutil.which(os.environ.get("CXX", "clang++"))
    if not cxx:
        raise SystemExit("Set CXX to Clang")
    with tempfile.TemporaryDirectory(prefix="vu0-") as tmp:
        work = Path(tmp)
        flags = [cxx, "-std=c++20", "-O1", "-I", ROOT, "-I", ROOT / "runtime/include"]
        gen = work / "generator.cpp"
        exe = work / ("generator.exe" if os.name == "nt" else "generator")
        gen.write_text(GEN)
        subprocess.run([*flags, gen, ROOT / "runtime/src/os.cpp", "-o", exe], check=True)
        src = work / "check.cpp"
        subprocess.run([exe, src], check=True)
        with src.open("a") as out:
            out.write(EXEC)
        check = work / ("check.exe" if os.name == "nt" else "check")
        subprocess.run([*flags, src, "-o", check], check=True)
        subprocess.run([check], check=True)


if __name__ == "__main__":
    main()
