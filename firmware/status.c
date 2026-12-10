/* ATtiny402. Independent, voltage-filtered CH224A port at 7-bit address 0x32.
   Default oscillator, clock prescaler /6. Both private wires are open drain. */
#ifndef F_CPU
#define F_CPU 3333333UL
#endif
#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include <util/delay.h>
#include <stdbool.h>
#include <stdint.h>

#define SDA PIN6_bm
#define SCL PIN7_bm
#include "policy.h"
static volatile uint8_t cache[5] = {1, 0, 0, 0, 0};
static volatile uint8_t requested;

static void drive_low(uint8_t mask) { PORTA.DIRSET = mask; }
static void release(uint8_t mask) { PORTA.DIRCLR = mask; }
static bool high(uint8_t mask) { return (PORTA.IN & mask) != 0; }

static bool clock_high(void) {
    release(SCL);
    for (uint8_t i = 0; i < 100; i++) {
        if (high(SCL)) { _delay_us(5); return true; }
        _delay_us(5);
    }
    return false;
}

static bool start(void) {
    release(SDA);
    if (!clock_high() || !high(SDA)) return false;
    drive_low(SDA);
    _delay_us(5);
    drive_low(SCL);
    return true;
}
static void stop(void) {
    drive_low(SDA);
    _delay_us(5);
    clock_high();
    release(SDA);
    _delay_us(5);
}
static bool bit(bool one, bool *sample) {
    if (one) release(SDA); else drive_low(SDA);
    _delay_us(5);
    if (!clock_high()) return false;
    *sample = high(SDA);
    drive_low(SCL);
    _delay_us(5);
    return true;
}
static bool send_byte(uint8_t byte) {
    bool level;
    for (uint8_t mask = 0x80; mask; mask >>= 1)
        if (!bit((byte & mask) != 0, &level)) return false;
    return bit(true, &level) && !level;
}
static bool read_status(uint8_t addr, uint8_t reg, uint8_t *value) {
    bool level;
    uint8_t data = 0;
    /* Status polling accesses only these two read-only registers. */
    if ((addr != 0x22 && addr != 0x23) || (reg != 0x09 && reg != 0x50)) return false;
    bool ok = start() && send_byte(addr << 1) && send_byte(reg)
        && start() && send_byte((addr << 1) | 1);
    for (uint8_t i = 0; ok && i < 8; i++) {
        ok = bit(true, &level);
        if (ok) data = (data << 1) | level;
    }
    if (ok) ok = bit(true, &level); /* master NACK on last byte */
    stop();
    if (ok) *value = data;
    return ok;
}

static bool set_voltage(uint8_t addr, uint8_t volts) {
    uint8_t code = pd_selection(volts);
    if (!code || (addr != 0x22 && addr != 0x23)) return false;
    bool ok = start() && send_byte(addr << 1) && send_byte(0x0a) && send_byte(code);
    stop();
    return ok;
}

ISR(TWI0_TWIS_vect) {
    static request_frame incoming;
    static uint8_t frame[5], index;
    uint8_t flags = TWI0.SSTATUS;
    if (flags & (TWI_BUSERR_bm | TWI_COLL_bm)) {
        incoming.active = false;
        TWI0.SSTATUS = flags & (TWI_BUSERR_bm | TWI_COLL_bm);
        TWI0.SCTRLB = TWI_SCMD_COMPTRANS_gc;
    } else if (flags & TWI_APIF_bm) {
        if (!(flags & TWI_AP_bm)) {
            uint8_t volts = finish(&incoming);
            if (volts) requested = volts;
            TWI0.SSTATUS = TWI_APIF_bm;
        } else if (flags & TWI_DIR_bm) {
            incoming.active = false;
            for (index = 0; index < sizeof frame; index++) frame[index] = cache[index];
            index = 0;
            TWI0.SCTRLB = TWI_SCMD_RESPONSE_gc;
        } else {
            incoming = (request_frame){.active=true};
            TWI0.SCTRLB = TWI_SCMD_RESPONSE_gc;
        }
    } else if (flags & TWI_DIF_bm) {
        if (!(flags & TWI_DIR_bm) && incoming.active) {
            accept_byte(&incoming, TWI0.SDATA);
            bool valid = incoming.length == 1 && pd_selection(incoming.volts);
            TWI0.SCTRLB = TWI_SCMD_RESPONSE_gc | (valid ? 0 : TWI_ACKACT_bm);
        } else if ((flags & TWI_DIR_bm) && !(index && (flags & TWI_RXACK_bm))) {
            TWI0.SDATA = index < sizeof frame ? frame[index++] : 0xff;
            TWI0.SCTRLB = TWI_SCMD_RESPONSE_gc;
        } else {
            TWI0.SCTRLB = TWI_SCMD_COMPTRANS_gc;
        }
    }
}

int main(void) {
    PORTA.OUTCLR = SDA | SCL;
    release(SDA | SCL);
    TWI0.SADDR = 0x32 << 1;
    TWI0.SCTRLA = TWI_ENABLE_bm | TWI_DIEN_bm | TWI_APIEN_bm | TWI_PIEN_bm;
    sei();
    for (;;) {
        uint8_t flags = 0, current = 0, addr;
        for (addr = 0x22; addr <= 0x23; addr++)
            if (read_status(addr, 0x09, &flags) && read_status(addr, 0x50, &current)) break;
        ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
            cache[1] = addr <= 0x23 ? addr : 0;
            cache[2] = addr <= 0x23 ? flags : 0;
            cache[3] = addr <= 0x23 ? current : 0;
        }
        uint8_t volts;
        ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
            volts = requested;
            requested = 0;
        }
        if (volts) cache[4] = set_voltage(addr, volts) ? volts : 0;
        _delay_ms(100);
    }
}
