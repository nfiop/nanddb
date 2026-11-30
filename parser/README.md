# Demo: reading database.cborbin with QCBOR

`nanddb_parse.c` is a small C example of decoding the database's CBOR file
(`database.cborbin`) with [QCBOR](https://github.com/laurencelundblade/QCBOR).

The file is a CBOR array with one map per part. Each map has one text-string key per
column; a value is a text string, a number (integer or double), or `null` for an empty
cell. The demo enters the array and then each map, walks the map's items, and prints a
few columns of each part:

```
Samsung       K9F1G08U0D-B              parallel      1024 Mbit  page  2048+64    ID EC F1 00 95 40
```

## Build and run

QCBOR is a git submodule in `external/QCBOR`. `build.sh` fetches it if it isn't yet
(`git submodule update --init`), then builds it and the demo with `make`. QCBOR is
compiled into `build/`, so the submodule's own tree stays clean.

```sh
cd parser
./build.sh                                              # builds ./nanddb_parse
./nanddb_parse ../build/database.cborbin               # every part
./nanddb_parse ../build/database.cborbin K9F1G08       # parts starting with K9F1G08
./build.sh clean                                        # removes build/ and the program
```

Get `database.cborbin` from the latest release, or build it with `python3 build.py` at
the top of the repository. Needs a C compiler and `make` (on Debian or Ubuntu,
`build-essential`). `make QCBOR_DIR=/path/to/QCBOR` builds against another QCBOR
checkout.

Limit: QCBOR 1.x decodes arrays of up to 65,534 items, well above the number of parts.

## License

The files in this directory are under the MIT License (see [LICENSE](LICENSE)), unlike
the database itself. QCBOR has its own license (BSD 3-Clause).
