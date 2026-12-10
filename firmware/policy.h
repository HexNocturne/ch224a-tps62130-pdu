#ifndef PDU_POLICY_H
#define PDU_POLICY_H
#include <stdbool.h>
#include <stdint.h>

static inline uint8_t pd_selection(uint8_t volts) {
    switch (volts) {
    case 9:  return 1;
    case 12: return 2;
    case 15: return 3;
    default: return 0;
    }
}

typedef struct { bool active; uint8_t length, volts; } request_frame;

static inline void accept_byte(request_frame *f, uint8_t byte) {
    if (f->length < 2) f->length++;
    if (f->length == 1) f->volts = byte;
}

static inline uint8_t finish(request_frame *f) {
    uint8_t volts = f->active && f->length == 1 && pd_selection(f->volts) ? f->volts : 0;
    f->active = false;
    return volts;
}
#endif
