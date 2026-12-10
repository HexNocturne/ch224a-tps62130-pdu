#include "../firmware/policy.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    assert(pd_selection(9) == 1 && pd_selection(12) == 2 && pd_selection(15) == 3);
    for (unsigned first = 0; first <= 255; first++) {
        request_frame f = {.active = true};
        assert(!finish(&f));
        f.active = true;
        accept_byte(&f, first);
        assert(finish(&f) == (first == 9 || first == 12 || first == 15 ? first : 0));
        assert(!finish(&f));
        for (unsigned next = 0; next <= 255; next++) {
            f = (request_frame){.active = true};
            accept_byte(&f, first);
            accept_byte(&f, next);
            assert(!finish(&f));
        }
    }
    request_frame long_frame = {.active = true};
    for (unsigned i = 0; i < 1025; i++) accept_byte(&long_frame, 15);
    assert(!finish(&long_frame));
    puts("256 single-byte values, 65536 two-byte frames, empty and overlength cases passed");
}
