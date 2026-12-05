/* Shared ZVLOOK01 package digest helpers.
 *
 * Used by the on-camera loader (src/v3_loader.c) and by the host unit test
 * (tests/test_pkg_digest.c) so both sides compute the same numbers from the
 * same source.  Freestanding: stdint only, no libc.
 *
 * Why a second digest exists
 * --------------------------
 * The ZVLOOK01 file trailer CRC32 is a *layout seal*, not a content digest.
 * Every record ends with its own CRC32 field, and appending the CRC of a
 * message to that message cancels the message out of the running CRC.  The
 * file CRC therefore collapses to a function of the header alone: two
 * packages with the same version, record count and record size always carry
 * the same file CRC even when every look inside differs.  Verified on the
 * upstream bundles: default-18 (18 looks) is 0x5c6715ff, and so is the
 * converted default-18-film (18 looks, completely different curves).
 *
 * The kernel keeps the digest we hand to FD_CATALOG as the identity of the
 * loaded catalogue, and the loader prints it in load.log and in the manifest,
 * so it has to change when the package changes.  The fingerprint below hashes
 * the header plus the payload of every record (record CRC fields excluded),
 * which makes it a function of the actual curves.
 */
#ifndef ZVC_PKG_DIGEST_H
#define ZVC_PKG_DIGEST_H

#include <stdint.h>

#define ZVC_PKG_HDR_SIZE   20u
#define ZVC_PKG_REC_SIZE   2156u
#define ZVC_PKG_MAX_SLOTS  18u

/* CRC-32 (IEEE 802.3, reflected) with the same convention as zlib.crc32.
 * The running value is the raw register; the complement is applied once at
 * the end, exactly like zlib does. */
static inline uint32_t zvc_crc32_update(uint32_t crc, const uint8_t *p, uint32_t n)
{
    uint32_t i;
    int b;
    for (i = 0; i < n; i++) {
        crc ^= p[i];
        for (b = 0; b < 8; b++)
            crc = (crc >> 1) ^ (0xedb88320u & (uint32_t)(-(int32_t)(crc & 1u)));
    }
    return crc;
}

static inline uint32_t zvc_crc32_buf(const uint8_t *p, uint32_t n)
{
    return ~zvc_crc32_update(0xffffffffu, p, n);
}

/* Content fingerprint of a ZVLOOK01 package. */
static inline uint32_t zvc_pkg_fingerprint(const uint8_t *buf, uint32_t count)
{
    uint32_t raw = 0xffffffffu;
    uint32_t i;
    raw = zvc_crc32_update(raw, buf, ZVC_PKG_HDR_SIZE);
    for (i = 0; i < count; i++) {
        const uint8_t *rec = buf + ZVC_PKG_HDR_SIZE + i * ZVC_PKG_REC_SIZE;
        raw = zvc_crc32_update(raw, rec, ZVC_PKG_REC_SIZE - 4u);
    }
    return ~raw;
}

#endif /* ZVC_PKG_DIGEST_H */
