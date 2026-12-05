# SPI NAND parts missing from Linux

**These results are true as of 5.12.2026.** Linux and the database both change, so parts listed here as missing may have been added since.

A comparison of this database's SPI NAND parts with the SPI NAND drivers of Linux 7.4-rc5 (`drivers/mtd/nand/spi/`, commit fe6ff8d5d (2026-11-29)). Database: as of 5.12.2026, 403 SPI parts (quad and octal). Linux lists 133 SPI NAND devices from 16 manufacturers.

Draft Linux entries for the parts missing with a known ID, generated from the database: [linux_spi_nand_drafts.md](linux_spi_nand_drafts.md).

## How parts were matched

Linux identifies an SPI NAND by its ID: it reads the ID three ways (no dummy byte, an address byte, a dummy byte), and the first manufacturer table with an entry for that maker code and those device bytes, read that way, decides the device. So a part counts as **supported** when its ID bytes in the database match a kernel entry's maker code and device bytes, whatever the kernel calls it.

- **Supported by ID:** the ID bytes match a kernel entry.
- **Supported by name (probably):** the database has no ID for the part, but its part number starts with a kernel entry's name (`x` in a kernel name matches any character). The kernel entry's ID is shown; the part is supported if it returns that ID.
- **Missing, ID known:** the part's ID matches no kernel entry. The kernel won't detect it.
- **Missing, ID unknown:** no ID in the database and no kernel entry by that name. Probably missing, but it can't be confirmed without the ID.
- **Detected as another device:** the ID matches only another vendor's entry, for a device of another size. The kernel would find it, with the wrong geometry.

## Summary

| Vendor | SPI parts | Supported by ID | Supported by name | Missing, ID known | Missing, ID unknown | Detected as another device |
|---|---:|---:|---:|---:|---:|---:|
| Alliance Memory | 21 | 1 | – | 20 | – | – |
| Dosilicon | 33 | 7 | – | 26 | – | – |
| ESMT | 13 | 4 | – | 1 | 7 | 1 |
| Etron Technology | 24 | – | – | 22 | 2 | – |
| GigaDevice | 6 | 4 | – | 2 | – | – |
| ISSI | 14 | 6 | 4 | – | 4 | – |
| Kioxia | 2 | 2 | – | – | – | – |
| Longsys | 24 | 2 | 3 | 4 | 15 | – |
| Macronix | 22 | 12 | 10 | – | – | – |
| Micron | 21 | 12 | 8 | – | 1 | – |
| SkyHigh | 3 | – | 3 | – | – | – |
| Toshiba | 6 | 6 | – | – | – | – |
| Winbond | 176 | 110 | 10 | 56 | – | – |
| XTX | 38 | 19 | 5 | 12 | 2 | – |
| **All** | **403** | **185** | **43** | **143** | **31** | **1** |

Counts are of part numbers. Many are orderable variants of one device (package, temperature grade), so the lists below group them by ID.

## Missing, ID known

One row per device ID. Each needs a `SPINAND_INFO` entry in the vendor's driver (Etron has no driver at all; Longsys parts go in `foresee.c`, its FORESEE brand). `–` in the Vcc column: the database has no Vcc for the part.

### Alliance Memory (driver: `alliancememory.c`)

| ID | Parts | Density | Vcc | Page + spare | Note |
|---|---|---|---|---|---|
| `52 25` | `AS5F31G04SND` | 1Gb | 3.3 V | 2048 + 64 |  |
| `52 2D` | `AS5F38G04SND` | 8Gb | 3.3 V | 4096 + 256 |  |
| `52 2E` | `AS5F32G04SND-08LIN` | 2Gb | 3.3 V | 2048 + 128 |  |
| `52 3A` | `AS5F32G04SNDA` | 2Gb | 3.3 V | 2048 + 128 |  |
| `52 3B` | `AS5F34G04SNDA` | 4Gb | 3.3 V | 2048 + 128 | kernel has `AS5F34G04SND` (52 2F), another die |
| `52 3C` | `AS5F38G04SNDA` | 8Gb | 3.3 V | 2048 + 128 |  |
| `52 41` | `AS5F32G04SNDB` | 2Gb | 3.3 V | 2048 + 128 |  |
| `52 42` | `AS5F34G04SNDB` | 4Gb | 3.3 V | 2048 + 128 | kernel has `AS5F34G04SND` (52 2F), another die |
| `52 4A` | `AS5F32G04SNDC` | 2Gb | 3.3 V | 2048 + 128 |  |
| `52 4B` | `AS5F34G04SNDC` | 4Gb | 3.3 V | 4096 + 256 | kernel has `AS5F34G04SND` (52 2F), another die |
| `52 4C` | `AS5F31G04SNDC` | 1Gb | 3.3 V | 2048 + 128 |  |
| `52 4D` | `AS5F38G04SNDC` | 8Gb | 3.3 V | 4096 + 256 |  |
| `52 8D` | `AS5F18G04SND` | 8Gb | 1.8 V | 4096 + 256 |  |
| `52 8E` | `AS5F12G04SND` | 2Gb | 1.8 V | 2048 + 128 |  |
| `52 8F` | `AS5F14G04SND` | 4Gb | 1.8 V | 2048 + 128 |  |
| `52 93` | `AS5F18G04SNDB` | 8Gb | 1.8 V | 4096 + 256 |  |
| `52 94` | `AS5F11G04SNDC` | 1Gb | 1.8 V | 2048 + 128 |  |
| `52 95` | `AS5F12G04SNDC` | 2Gb | 1.8 V | 2048 + 128 |  |
| `52 96` | `AS5F14G04SNDC` | 4Gb | 1.8 V | 4096 + 256 |  |
| `52 97` | `AS5F18G04SNDC` | 8Gb | 1.8 V | 4096 + 256 |  |

### Dosilicon (driver: `dosilicon.c`)

| ID | Parts | Density | Vcc | Page + spare | Note |
|---|---|---|---|---|---|
| `E5 22` | `DS35M2GA-A2B`, `DS35M2GA-A2E`, `DS35M2GA-IB`, `DS35M2GA-JB` | 2Gb | 1.8 V | 2048 + 64 |  |
| `E5 62` | `DS35M2GBS-A1B`, `DS35M2GBS-A1E`, `DS35M2GBS-A2B`, `DS35M2GBS-A2E` and 1 more | 2Gb | 1.8 V | 2048 + 128 |  |
| `E5 72` | `DS35Q2GA-A2B`, `DS35Q2GA-A2E`, `DS35Q2GA-IB`, `DS35Q2GA-JB` | 2Gb | 3.3 V | 2048 + 64 |  |
| `E5 A1` | `DS35M1GB-IB`, `DS35M1GB-ID` | 1Gb | 1.8 V | 2048 + 128 |  |
| `E5 A2` | `DS35M2GB-IB` | 2Gb | 1.8 V | 2048 + 128 |  |
| `E5 A5` | `DS35M12B-IB` | 512Mb | 1.8 V | 2048 + 128 |  |
| `E5 B2` | `DS35Q2GBS-A1B`, `DS35Q2GBS-A1E`, `DS35Q2GBS-A2B`, `DS35Q2GBS-A2E` and 1 more | 2Gb | 3.3 V | 2048 + 128 |  |
| `E5 F1` | `DS35Q1GB-IB`, `DS35Q1GB-ID` | 1Gb | 3.3 V | 2048 + 128 |  |
| `E5 F2` | `DS35Q2GB-IB` | 2Gb | 3.3 V | 2048 + 128 |  |
| `E5 F5` | `DS35Q12B-IB` | 512Mb | 3.3 V | 2048 + 128 |  |

### ESMT (driver: `esmt.c`)

| ID | Parts | Density | Vcc | Page + spare | Note |
|---|---|---|---|---|---|
| `8C 2D` | `F50D1G41LC(2P)` | 1Gb | 1.8 V | 2048 + 64 |  |

### Etron Technology (no Linux driver)

| ID | Parts | Density | Vcc | Page + spare | Note |
|---|---|---|---|---|---|
| `D5 25` | `EM73C044VCF-H` | 1Gb | 3.3 V | 2048 + 64 |  |
| `D5 2D` | `EM73F044VCA-H` | 8Gb | 3.3 V | 4096 + 256 |  |
| `D5 3A` | `EM73D044VCO-H` | 2Gb | 3.3 V | 2048 + 128 |  |
| `D5 3B` | `EM73E044VCE-H` | 4Gb | 3.3 V | 2048 + 128 |  |
| `D5 3C` | `EM73F044VCB-H` | 8Gb | 3.3 V | 2048 + 128 |  |
| `D5 41` | `EM73D044VCR-H` | 2Gb | 3.3 V | 2048 + 64 |  |
| `D5 42` | `EM73E044VCG-H` | 4Gb | 3.3 V | 2048 + 64 |  |
| `D5 43` | `EM73E044VCJ-H` | 4Gb | 3.3 V | 2048 + 128 |  |
| `D5 46` | `EM73D044VCT-H` | 2Gb | 3.3 V | 2048 + 128 |  |
| `D5 4A` | `EM73D044VCU-H` | 2Gb | 3.3 V | 2048 + 128 |  |
| `D5 4B` | `EM73E044VCK-H` | 4Gb | 3.3 V | 4096 + 256 |  |
| `D5 4C` | `EM73C044VCH-H` | 1Gb | 3.3 V | 2048 + 128 |  |
| `D5 4D` | `EM73F044VCE-H` | 8Gb | 3.3 V | 4096 + 256 |  |
| `D5 85` | `EM78C044VCF-H` | 1Gb | 1.8 V | 2048 + 64 |  |
| `D5 8C` | `EM78E044VCA-H` | 4Gb | 1.8 V | 4096 + 256 |  |
| `D5 8D` | `EM78F044VCA-H` | 8Gb | 1.8 V | 4096 + 256 |  |
| `D5 8E` | `EM78D044VCM-H` | 2Gb | 1.8 V | 2048 + 128 |  |
| `D5 8F` | `EM78E044VCD-H` | 4Gb | 1.8 V | 2048 + 128 |  |
| `D5 94` | `EM78C044VCG-H` | 1Gb | 1.8 V | 2048 + 128 |  |
| `D5 95` | `EM78D044VCG-H` | 2Gb | 1.8 V | 2048 + 128 |  |
| `D5 96` | `EM78E044VCE-H` | 4Gb | 1.8 V | 4096 + 256 |  |
| `D5 97` | `EM78F044VCC-H` | 8Gb | 1.8 V | 4096 + 256 |  |

### GigaDevice (driver: `gigadevice.c`)

| ID | Parts | Density | Vcc | Page + spare | Note |
|---|---|---|---|---|---|
| `C8 84` | `GD5F4GM7RE` | 4Gb | 1.8 V | 4096 + 256 |  |
| `C8 94` | `GD5F4GM7UE` | 4Gb | 3.3 V | 4096 + 256 |  |

### Longsys (driver: `foresee.c`)

| ID | Parts | Density | Vcc | Page + spare | Note |
|---|---|---|---|---|---|
| `CD 53 53` | `F35SQB004G-WAT`, `F35SQB004G-WWT` | 4Gb | 3.3 V | ? |  |
| `CD 62 62` | `F35UQA002G-WAT`, `F35UQA002G-WWT` | 2Gb | 1.8 V | 2048 + 64 |  |

### Winbond (driver: `winbond.c`)

| ID | Parts | Density | Vcc | Page + spare | Note |
|---|---|---|---|---|---|
| `EF 12 22` | `W25N02LWCBIG`, `W25N02LWCBIGG`, `W25N02LWCEIG`, `W25N02LWCEIGG` and 2 more | 2Gb | 1.8 V | 2048 + 128 |  |
| `EF 8A 22` | `W25N02LVCBIG`, `W25N02LVCBIGG`, `W25N02LVCEIG`, `W25N02LVCEIGG` and 4 more | 2Gb | 3.3 V | 2048 + 128 |  |
| `EF 8B 23` | `W25N04LVCBIG`, `W25N04LVCBIGG`, `W25N04LVCEIG`, `W25N04LVCEIGG` and 2 more | 4Gb | 3.3 V | 4096 + 256 |  |
| `EF 8C 24` | `W25N08LVTBIG`, `W25N08LVTBIGG`, `W25N08LVZEIG`, `W25N08LVZEIGG` | 8Gb | 3.3 V | 4096 + 256 |  |
| `EF AA 20` | `W25N512GVEIG`, `W25N512GVEIGG`, `W25N512GVEIT`, `W25N512GVEITG` | 512Mb | 3.3 V | 2048 + 64 |  |
| `EF BE 21` | `W25N01KWZEIE`, `W25N01KWZEIEG`, `W25N01KWZEIG`, `W25N01KWZEIGG` and 24 more | 1Gb | 1.8 V | 2048 + 64 |  |

### XTX (driver: `xtx.c`)

| ID | Parts | Density | Vcc | Page + spare | Note |
|---|---|---|---|---|---|
| `0B 11` | `XT26G01CBGIGA`, `XT26G01CWSIGA`, `XT26G01CWSIGT` | 1Gb | 3.3 V | 2048 + 128 |  |
| `0B 12` | `XT26G02CWSIGA` | 2Gb | 3.3 V | 2048 + 128 |  |
| `0B 13` | `XT26G04CWSIGA`, `XT26G04CWSIGA-B` | 4Gb | 3.3 V | 4096 + 256 |  |
| `0B 15` | `XT26G11CWSIGA`, `XT26G11CWSIGA-B` | 1Gb | 3.3 V | 2048 + 128 |  |
| `0B 37` | `XT26G08DWSIGA` | 8Gb | 3.3 V | 4096 + 256 |  |
| `0B 55` | `XT26Q12DWSIGA` | 2Gb | 1.8 V | 2048 + 128 |  |
| `0B 56` | `XT26Q14DWSIGA` | 4Gb | 1.8 V | 4096 + 256 |  |
| `0B 58` | `XT26Q18DWSIGA` | 8Gb | 1.8 V | 4096 + 256 |  |

## Missing, ID unknown

No ID in the database (the datasheet's ID table wasn't read, or isn't there) and no kernel entry by name. Grouped by family.

| Vendor | Parts | Density | Vcc |
|---|---|---|---|
| ESMT | `F50D2G41XA(2B)`, `F50D2G41XA(2BE)` | 2Gb | 1.8 V |
| ESMT | `F50D4G41XB(2X)`, `F50D4G41XB(2XE)` | 4Gb | 1.8 V |
| ESMT | `F50L2G41XA(2B)`, `F50L2G41XA(2BE)` | 2Gb | 3.3 V |
| ESMT | `F50L4G41XB(2X)` | 4Gb | 3.3 V |
| Etron Technology | `EM73C044VCG-H` | 1Gb | – |
| Etron Technology | `EM73D044VCS-H` | 2Gb | – |
| ISSI | `IS37SML01G8B` | 1Gb | 3.3 V |
| ISSI | `IS37SML02G8B` | 2Gb | 3.3 V |
| ISSI | `IS38SML01G8B` | 1Gb | 3.3 V |
| ISSI | `IS38SML02G8B` | 2Gb | 3.3 V |
| Longsys | `F35SQA512M-VAT`, `F35SQA512M-VWT`, `F35SQA512M-WAT`, `F35SQA512M-WWR` and 1 more | 512Mb | 3.3 V |
| Longsys | `F35UQA001G-W2R`, `F35UQA001G-WAT`, `F35UQA001G-WWR`, `F35UQA001G-WWT` | 1Gb | 1.8 V |
| Longsys | `F35UQA512M-VAT`, `F35UQA512M-VWR`, `F35UQA512M-VWT`, `F35UQA512M-WAT` and 2 more | 512Mb | 1.8 V |
| Micron | `MT29F1G01ABBFD12-AAT:F` | 1Gb | 1.8 V |
| XTX | `XT26G01FWSIGA` | 1Gb | 3.3 V |
| XTX | `XT26G02ELGIGA` | 2Gb | 3.3 V |

## Detected as another device

`F50L2G41KA(2V)` (ESMT, 2 Gb, 3.3 V) returns `C8 41 7F 7F 7F` (from its datasheet). ESMT's `C8` table has no entry for device byte `41`, and GigaDevice shares maker code `C8`: in the third ID read (dummy byte) `41` matches `GD5F1GQ5RExxG`, a 1 Gb 1.8 V GigaDevice part. Linux would use it as a 1 Gb device with 1024 blocks instead of 2048. An entry in `esmt.c` read with an address byte (as ESMT's other entries are) would be found first.

## Geometry the kernel and the database disagree on

Parts the kernel supports, where its entry's geometry differs from the database. Each was checked in the part's datasheet (the last column).

| Kernel entry | Database parts | Database | Kernel | The datasheet |
|---|---|---|---|---|
| `MX35LF1GE4AB` (macronix.c) | `MX35LF1GE4AB Z4IG` | spare 96 | spare 64 | The datasheet states (2048+96) and its parameter page 96: the database is right; the kernel entry is for an older die with the same ID. |
| `MX35LF2GE4AD` (macronix.c) | `MX35LF2GE4AD` | spare 128 | spare 64 | The datasheet gives two spare sizes: the kernel's with on-chip ECC enabled, the database's with it disabled (physical). The kernel's MX35UF…GE4AD entries use the physical size; these 3 V entries use the usable one. |
| `MX35LF4GE4AD` (macronix.c) | `MX35LF4GE4AD` | spare 256 | spare 128 | The datasheet gives two spare sizes: the kernel's with on-chip ECC enabled, the database's with it disabled (physical). The kernel's MX35UF…GE4AD entries use the physical size; these 3 V entries use the usable one. |
| `TC58CVG0S3HRAIG` (toshiba.c) | `TC58CVG0S3HQAIE` | spare 64 | spare 128 | The datasheet states the database's page + spare, and its parameter page the same spare: the database is right. The kernel matches this ID to the HRAIG die, with twice the spare. |
| `TC58CVG1S3HRAIG` (toshiba.c) | `TC58CVG1S3HQAIE` | spare 64 | spare 128 | The datasheet states the database's page + spare, and its parameter page the same spare: the database is right. The kernel matches this ID to the HRAIG die, with twice the spare. |
| `TC58CVG2S0HRAIG` (toshiba.c) | `TC58CVG2S0HQAIE` | spare 128 | spare 256 | The datasheet states the database's page + spare, and its parameter page the same spare: the database is right. The kernel matches this ID to the HRAIG die, with twice the spare. |
| `TC58CVG2S0HRAIJ` (toshiba.c) | `TC58CVG2S0HRAIJ` | spare 128 | spare 256 | The datasheet states the database's page + spare, and its parameter page the same spare: the database is right. The kernel matches this ID to the HRAIG die, with twice the spare. |
| `TC58CYG0S3HRAIG` (toshiba.c) | `TC58CYG0S3HQAIE` | spare 64 | spare 128 | The datasheet states the database's page + spare, and its parameter page the same spare: the database is right. The kernel matches this ID to the HRAIG die, with twice the spare. |
| `TC58CYG1S3HRAIG` (toshiba.c) | `TC58CYG1S3HQAIE` | spare 64 | spare 128 | The datasheet states the database's page + spare, and its parameter page the same spare: the database is right. The kernel matches this ID to the HRAIG die, with twice the spare. |
| `TC58CYG1S3HRAIJ` (toshiba.c) | `TC58CYG1S3HRAIJ` | spare 64 | spare 128 | The datasheet states the database's page + spare, and its parameter page the same spare: the database is right. The kernel matches this ID to the HRAIG die, with twice the spare. |
| `TC58CYG2S0HRAIG` (toshiba.c) | `TC58CYG2S0HQAIE` | spare 128 | spare 256 | The datasheet states the database's page + spare, and its parameter page the same spare: the database is right. The kernel matches this ID to the HRAIG die, with twice the spare. |

## Supported

For reference, the kernel entries that the database's parts matched, and how many part numbers each covers.

| Kernel entry | ID | Parts | Matched by |
|---|---|---:|---|
| `AS5F34G04SND` | `52 2F` | 1 | ID |
| `DS35M1GA` | `E5 21` | 3 | ID |
| `DS35Q1GA` | `E5 71` | 4 | ID |
| `F35SQA001G` | `CD 71 71` | 3 | name |
| `F35SQA002G` | `CD 72 72` | 2 | ID |
| `F50D1G41LB` | `8C 11 7F 7F 7F` | 1 | ID |
| `F50D2G41KA` | `8C 51 7F 7F 7F` | 1 | ID |
| `F50L1G41LB` | `8C 01 7F 7F 7F` | 1 | ID |
| `F50L1G41LC` | `8C 2C` | 1 | ID |
| `GD5F1GM7RExxG` | `C8 81` | 1 | ID |
| `GD5F1GM7UExxG` | `C8 91` | 1 | ID |
| `GD5F1GM9RExxG` | `C8 81 01` | 1 | ID |
| `GD5F1GM9UExxG` | `C8 91 01` | 1 | ID |
| `GD5F1GQ5RExxH` | `C8 21` | 2 | ID |
| `GD5F1GQ5UExxG` | `C8 51` | 1 | ID |
| `GD5F2GM7RExxG` | `C8 82` | 1 | ID |
| `GD5F2GM7UExxG` | `C8 92` | 1 | ID |
| `IS37/38SML04G8` | `9D 34` | 2 | ID |
| `IS37/38SMW01G8B` | `9D 15` | 2 | name |
| `IS37/38SMW02G8B` | `9D 25` | 2 | name |
| `IS37/38SMW04G8B` | `9D 35` | 2 | ID |
| `MT29F1G01ABAFD` | `2C 15` | 4 | ID |
| `MT29F2G01ABAGD` | `2C 24` | 5 | ID |
| `MT29F2G01ABBGD` | `2C 25` | 4 | name |
| `MT29F4G01ABAFD` | `2C 34` | 3 | ID, name |
| `MT29F4G01ABBFD` | `2C 35` | 2 | ID |
| `MT29F8G01ADAFD` | `2C 46` | 1 | name |
| `MT29F8G01ADBFD` | `2C 47` | 1 | name |
| `MX35LF1G24AD` | `C2 14 03` | 1 | ID |
| `MX35LF1GE4AB` | `C2 12` | 2 | ID, name |
| `MX35LF2G14AC` | `C2 20` | 1 | ID |
| `MX35LF2G24AD` | `C2 24 03` | 2 | ID |
| `MX35LF2G24AD-Z4I8` | `C2 64 03` | 2 | ID |
| `MX35LF2GE4AD` | `C2 26 03` | 1 | name |
| `MX35LF4G24AD` | `C2 35 03` | 2 | ID |
| `MX35LF4G24AD-Z4I8` | `C2 75 03` | 2 | ID |
| `MX35LF4GE4AD` | `C2 37 03` | 1 | name |
| `MX35UF1G14AC` | `C2 90` | 1 | name |
| `MX35UF1G24AD` | `C2 94 03` | 1 | ID |
| `MX35UF1GE4AC` | `C2 92 01` | 1 | name |
| `MX35UF1GE4AD` | `C2 96 03` | 1 | name |
| `MX35UF2G14AC` | `C2 A0` | 1 | name |
| `MX35UF2G24AD` | `C2 A4 03` | 2 | ID |
| `MX35UF2G24AD-Z4I8` | `C2 E4 03` | 2 | ID |
| `MX35UF2GE4AC` | `C2 A2 01` | 1 | name |
| `MX35UF2GE4AD` | `C2 A6 03` | 1 | name |
| `MX35UF4G24AD` | `C2 B5 03` | 2 | ID |
| `MX35UF4G24AD-Z4I8` | `C2 F5 03` | 2 | ID |
| `MX35UF4GE4AD` | `C2 B7 03` | 1 | name |
| `S35ML01G300` | `01 14` | 1 | name |
| `S35ML01G301` | `01 15` | 1 | name |
| `S35ML02G300` | `01 25` | 1 | name |
| `S35ML04G300` | `01 35` | 1 | name |
| `TC58CVG0S3HRAIG` | `98 C2` | 1 | ID |
| `TC58CVG1S3HRAIG` | `98 CB` | 1 | ID |
| `TC58CVG2S0HRAIG` | `98 CD` | 1 | ID |
| `TC58CVG2S0HRAIJ` | `98 ED` | 1 | ID |
| `TC58CYG0S3HRAIG` | `98 B2` | 1 | ID |
| `TC58CYG1S3HRAIG` | `98 BB` | 1 | ID |
| `TC58CYG1S3HRAIJ` | `98 DB` | 1 | ID |
| `TC58CYG2S0HRAIG` | `98 BD` | 1 | ID |
| `W25N01GV` | `EF AA 21` | 18 | ID |
| `W25N01GW` | `EF BA 21` | 6 | ID |
| `W25N01JW` | `EF BC 21` | 12 | ID |
| `W25N01KV` | `EF AE 21` | 2 | ID |
| `W25N02JW` | `EF BF 22` | 8 | ID |
| `W25N02KV` | `EF AA 22` | 10 | ID |
| `W25N02KW` | `EF BA 22` | 10 | name |
| `W25N04KV` | `EF AA 23` | 12 | ID |
| `W25N04KW` | `EF BA 23` | 10 | ID |
| `W25N04LW` | `EF B2 23` | 8 | ID |
| `W25N08LW` | `EF B3 24` | 4 | ID |
| `W25N512GW` | `EF BA 20` | 4 | ID |
| `W35N02JW` | `EF DF 22` | 8 | ID |
| `W35N04JW` | `EF DF 23` | 8 | ID |
| `XT26G01D` | `0B 31` | 3 | ID |
| `XT26G02D` | `0B 32` | 3 | ID |
| `XT26G04D` | `0B 33` | 2 | ID |
| `XT26G11D` | `0B 34` | 1 | ID |
| `XT26G12D` | `0B 35` | 2 | ID |
| `XT26Q01D` | `0B 51` | 4 | ID, name |
| `XT26Q02D` | `0B 52` | 5 | ID, name |
| `XT26Q04D` | `0B 53` | 4 | ID, name |

49 kernel entries match no part in the database (parts the database doesn't list yet, e.g. from manufacturers it doesn't cover: ATO, FORESEE, Fudan Micro, HeYangTek, Paragon).

## Limits

- Only parts with ID bytes can be confirmed either way; the database has none for 74 of its 403 SPI parts.
- A device can need more than an ID entry to work well (ECC status, OOB layout, quad modes); this report only checks that the kernel would identify it.
- The kernel and the database spell some vendors differently (FORESEE is Longsys' brand).