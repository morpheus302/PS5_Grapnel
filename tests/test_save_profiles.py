"""(grapnel) The save profiles: host/nn_applet.c active_uid, cut out of the source and compiled with the options file's reader
stubbed. Profile 1, and no save_profile= line, give the game the user the port always had (user_uid), so its save folder is
save/5a3c9e1f0b7d24680000000000000001 as before the profiles; profiles 2 to 4 each give one of their own; a value off 1..4
is profile 1, said in the log; the choice is read once (the launch screen saved it before the game's first account call, and
a change needs the title started again). No game, GPU or console.

    python -I -B tests/test_save_profiles.py [--cc gcc]
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # (python -I leaves the check's own folder off the path)
from srccut import block, find   # noqa: E402

RUN_ALL_ARGS = ["--cc", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r'''#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); exit(1); } } while (0)
static int option_value = -1000, option_reads = 0, logged = 0;   /* (-1000: no save_profile= line) */
static char last_log[200];
static int ini_option(const char *key, int otherwise) {
    CHECK(!strcmp(key, "save_profile"));
    option_reads++;
    return option_value == -1000 ? otherwise : option_value;
}
static void hos_log(const char *fmt, ...) {
    logged++;
    snprintf(last_log, sizeof last_log, "%s", fmt);
}
/* USER_UID */
/* ACTIVE_UID */
static void folder(char *out, size_t cap) {   /* (as host/nn_fs.c names the save folder: high word, then low) */
    const uint64_t *u = active_uid();
    snprintf(out, cap, "%016llx%016llx", (unsigned long long)u[1], (unsigned long long)u[0]);
}
static void fresh(int value) { option_value = value, option_reads = 0, logged = 0, active_uid_ready = 0; }
int main(void) {
    char f[40];
    fresh(-1000);   /* no line: profile 1, the folder from before the profiles */
    folder(f, sizeof f);
    CHECK(!strcmp(f, "5a3c9e1f0b7d24680000000000000001"));
    CHECK(active_uid()[0] == user_uid[0] && active_uid()[1] == user_uid[1]);
    CHECK(option_reads == 1 && logged == 1);   /* (read once, said once) */
    fresh(1);
    folder(f, sizeof f);
    CHECK(!strcmp(f, "5a3c9e1f0b7d24680000000000000001"));
    const char *want[] = {"", "", "5a3c9e1f0b7d24680000000000000002", "5a3c9e1f0b7d24680000000000000003",
                          "5a3c9e1f0b7d24680000000000000004"};
    for (int p = 2; p <= HOS_PROFILES; p++) {
        fresh(p);
        folder(f, sizeof f);
        CHECK(!strcmp(f, want[p]));
        option_value = 1;   /* (the file changed after the first call: this run keeps its profile) */
        folder(f, sizeof f);
        CHECK(!strcmp(f, want[p]) && option_reads == 1);
    }
    const int bad[] = {0, -1, 5, 99};
    for (size_t i = 0; i < sizeof bad / sizeof *bad; i++) {
        fresh(bad[i]);
        folder(f, sizeof f);
        CHECK(!strcmp(f, "5a3c9e1f0b7d24680000000000000001"));
        CHECK(logged == 2 && strstr(last_log, "save profile"));   /* (the bad value said, then the profile) */
    }
    CHECK(HOS_PROFILES == 4);
    puts("PASS: profile 1 is the save folder from before; 2 to 4 each their own; a bad value is profile 1; read once");
    return 0;
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cc", default="gcc", help="a C or C++ compiler (the fixture is both)")
    a = p.parse_args()
    applet = (ROOT / "host/nn_applet.c").read_text(encoding="utf-8")
    uid_line = find(applet, "static const uint64_t user_uid[2] = ")
    user_uid = applet[uid_line:applet.index("\n", uid_line) + 1]
    start = find(applet, "#define HOS_PROFILES")
    active = applet[start:applet.index("\n", start) + 1] + "static uint64_t active_uid_words[2];\nstatic int active_uid_ready;\n" + \
        block(applet, "static const uint64_t *active_uid(void) {")
    src = FIXTURE.replace("/* USER_UID */", user_uid).replace("/* ACTIVE_UID */", active)
    cpp = a.cc.endswith("++")
    with tempfile.TemporaryDirectory(prefix="save-profiles-") as tmp:
        c = Path(tmp) / ("profiles.cpp" if cpp else "profiles.c")
        exe = Path(tmp) / "profiles"
        c.write_text(src, encoding="utf-8")
        std = ["-std=c++20"] if cpp else ["-std=c11"]
        subprocess.run([a.cc, *std, "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", str(c), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    main()
