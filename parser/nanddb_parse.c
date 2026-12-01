/*
 * SPDX-License-Identifier: MIT
 * Copyright (c) 2026 Liav A, nfiop - nanddb
 *
 * nanddb_parse: a small demo that reads database.cborbin with QCBOR.
 *
 * The file is a CBOR array of maps, one map per part. Each map has one
 * text-string key per column of the database; a value is a text string,
 * a number (integer or double), null when the cell is empty, or (t_r_us) an
 * array of two read times [ECC off, ECC on].
 *
 * The demo enters the array, then each map, and walks the map's items one
 * by one, keeping the few columns it prints. Walking the items (rather than
 * asking for each key with QCBORDecode_GetTextStringInMapSZ()) handles null
 * values without errors and needs a single pass over each map.
 *
 *   nanddb_parse database.cborbin              list every part
 *   nanddb_parse database.cborbin K9F1G08      only parts starting with this
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <inttypes.h>

#include "qcbor/qcbor_decode.h"
#include "qcbor/qcbor_spiffy_decode.h"

/* The columns this demo prints. Strings point into the file's buffer. */
typedef struct {
    UsefulBufC vendor;
    UsefulBufC device_name;
    UsefulBufC interface;
    UsefulBufC id_bytes;
    int64_t    total_size_b;     /* -1 when empty (null) */
    int64_t    page_size_b;
    int64_t    oob_size_b;
} Part;

/* Read a whole file into memory. */
static UsefulBufC read_file(const char *path)
{
    UsefulBufC out = NULLUsefulBufC;
    FILE *f = fopen(path, "rb");
    if (f == NULL)
        return out;
    if (fseek(f, 0, SEEK_END) == 0) {
        long size = ftell(f);
        void *data = size > 0 ? malloc((size_t)size) : NULL;
        if (data != NULL && fseek(f, 0, SEEK_SET) == 0 &&
            fread(data, 1, (size_t)size, f) == (size_t)size) {
            out.ptr = data;
            out.len = (size_t)size;
        } else {
            free(data);
        }
    }
    fclose(f);
    return out;
}

static int label_is(const QCBORItem *item, const char *name)
{
    return item->uLabelType == QCBOR_TYPE_TEXT_STRING &&
           UsefulBuf_Compare(item->label.string, UsefulBuf_FromSZ(name)) == 0;
}

static UsefulBufC as_string(const QCBORItem *item)
{
    return item->uDataType == QCBOR_TYPE_TEXT_STRING ? item->val.string : NULLUsefulBufC;
}

static int64_t as_int(const QCBORItem *item)
{
    return item->uDataType == QCBOR_TYPE_INT64 ? item->val.int64 : -1;
}

/* Decode one part: enter its map and walk its items. */
static QCBORError decode_part(QCBORDecodeContext *ctx, Part *p)
{
    QCBORItem map, item;

    memset(p, 0, sizeof(*p));
    p->total_size_b = p->page_size_b = p->oob_size_b = -1;

    QCBORDecode_EnterMap(ctx, &map);
    if (QCBORDecode_GetError(ctx) != QCBOR_SUCCESS)
        return QCBORDecode_GetError(ctx);

    /* For a map, uCount is the number of key/value pairs. VGetNextConsume()
     * returns each value whole: for an array (t_r_us "off;on") it also skips
     * the array's items, so they aren't counted as pairs of this map. */
    for (uint16_t i = 0; i < map.val.uCount; i++) {
        QCBORDecode_VGetNextConsume(ctx, &item);
        if (QCBORDecode_GetError(ctx) != QCBOR_SUCCESS)
            return QCBORDecode_GetError(ctx);

        if (label_is(&item, "vendor"))
            p->vendor = as_string(&item);
        else if (label_is(&item, "device_name"))
            p->device_name = as_string(&item);
        else if (label_is(&item, "interface"))
            p->interface = as_string(&item);
        else if (label_is(&item, "id_bytes"))
            p->id_bytes = as_string(&item);
        else if (label_is(&item, "total_size_b"))
            p->total_size_b = as_int(&item);
        else if (label_is(&item, "page_size_b"))
            p->page_size_b = as_int(&item);
        else if (label_is(&item, "oob_size_b"))
            p->oob_size_b = as_int(&item);
        /* every other column is skipped */
    }

    QCBORDecode_ExitMap(ctx);
    return QCBORDecode_GetError(ctx);
}

static int starts_with(UsefulBufC s, const char *prefix)
{
    size_t n = strlen(prefix);
    return s.ptr != NULL && s.len >= n && strncasecmp((const char *)s.ptr, prefix, n) == 0;
}

/* Print a string that may be empty (null in the file). */
static void put(UsefulBufC s, int width)
{
    if (s.ptr == NULL)
        printf("%-*s", width, "-");
    else
        printf("%-*.*s", width, (int)s.len, (const char *)s.ptr);
}

static void print_part(const Part *p)
{
    put(p->vendor, 14);
    put(p->device_name, 26);
    put(p->interface, 10);
    if (p->total_size_b >= 0)
        printf("%8" PRId64 " Mbit  ", p->total_size_b * 8 / (1024 * 1024));
    else
        printf("%8s       ", "-");
    if (p->page_size_b >= 0)
        printf("page %5" PRId64 "+%-4" PRId64 "  ", p->page_size_b, p->oob_size_b >= 0 ? p->oob_size_b : 0);
    else
        printf("%-16s", "page -");
    printf("ID ");
    put(p->id_bytes, 0);
    printf("\n");
}

int main(int argc, char **argv)
{
    if (argc < 2 || argc > 3) {
        fprintf(stderr, "usage: %s database.cborbin [part-number-prefix]\n", argv[0]);
        return 2;
    }
    const char *prefix = argc == 3 ? argv[2] : "";

    UsefulBufC cbor = read_file(argv[1]);
    if (cbor.ptr == NULL) {
        fprintf(stderr, "cannot read %s\n", argv[1]);
        return 1;
    }

    QCBORDecodeContext ctx;
    QCBORItem array;
    QCBORDecode_Init(&ctx, cbor, QCBOR_DECODE_MODE_NORMAL);

    /* The top level is one array; uCount is the number of parts. */
    QCBORDecode_EnterArray(&ctx, &array);
    QCBORError err = QCBORDecode_GetError(&ctx);

    unsigned shown = 0, total = 0;
    for (uint16_t i = 0; err == QCBOR_SUCCESS && i < array.val.uCount; i++) {
        Part p;
        err = decode_part(&ctx, &p);
        if (err != QCBOR_SUCCESS)
            break;
        total++;
        if (starts_with(p.device_name, prefix)) {
            print_part(&p);
            shown++;
        }
    }

    if (err == QCBOR_SUCCESS) {
        QCBORDecode_ExitArray(&ctx);
        err = QCBORDecode_Finish(&ctx);   /* also checks nothing is left over */
    }
    if (err != QCBOR_SUCCESS) {
        fprintf(stderr, "decoding failed after %u parts: %s\n", total, qcbor_err_to_str(err));
        free((void *)cbor.ptr);
        return 1;
    }

    printf("%u of %u parts\n", shown, total);
    free((void *)cbor.ptr);
    return 0;
}
