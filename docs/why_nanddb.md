# Why nanddb

## The problem

Software that reads or writes a NAND flash chip needs to know the chip: its page and
spare size, how many blocks it has, what ECC it needs, its timings and voltages. The
chip only says who it is, in two to eight ID bytes. Everything else is in its datasheet:
one PDF per part, in each vendor's own wording, often hard to find, and for older parts
often gone from the vendor's website.

So every tool that handles NAND keeps its own hand-written list of chips, and every list
is incomplete in its own way. Linux, for example, doesn't detect 141 of the SPI NAND
part numbers in this database whose IDs are known.

## What nanddb is

One table of **1,153 raw NAND parts from 22 vendors**, parallel and SPI: geometry, ID
bytes, voltages, timings, ECC requirement, endurance, valid blocks and package. **Every
value is traced** to the datasheet page or vendor source it came from, and automatic
checks keep the columns consistent with each other. It comes as CSV, JSON and CBOR, with
a website to search it and to identify a chip from its ID bytes.

## Who could use it

- **Chip programmers and NAND tools.** A programmer (open-source or commercial) can look
  up a chip by its ID and take its geometry and ECC from the table, instead of
  maintaining its own chip list. A list maintained by hand is what most of these tools
  get wrong first.
- **Linux, U-Boot and other bootloaders.** The database shows which parts their ID tables
  are missing, and drafts the entries: this project has prepared kernel patches for 70
  SPI NAND IDs that way.
- **Data recovery and forensics.** Reading a chip taken out of a device means knowing its
  spare area, its ECC strength and how many partial programs a page allows, often for
  old parts whose datasheets are hard to find.
- **Hardware designers and buyers.** Comparing parts across vendors (voltage, package,
  ID, ECC, endurance) helps find a second source or a drop-in replacement.
- **Simulation and testing.** Realistic geometries for Linux's `nandsim`
  (`utils/nandsim_cmd.py` prints the command for a part), emulators, and tests of flash
  translation layers.
- **Research and teaching.** A clean dataset for comparing ECC requirements, endurance
  or geometry across vendors and generations.

## What nfiop gets from it

nfiop builds tools that talk to NAND chips directly. The database is the knowledge they
share:

- **ImNAND and ufedm-server:** recognising a chip from its ID and configuring it.
- **ufedm and ufedmd:** the ECC strength and spare layout that userspace ECC handling
  needs.
- **usbnfc:** the timings (tRC, tWC) and voltages a USB NAND controller must respect.
- **The planned chip emulation and open FTL:** realistic parameters to emulate, and the
  bad-block and endurance figures an FTL must plan for.

It also makes nfiop visible: the website, the Linux reports and upstream patches are
useful to people who never use nfiop's own tools, and every correction they send back
makes the data better for nfiop too.

## The license, in short

nanddb is **not** OSI open source: it has its own, mostly permissive license
([LICENSE.md](../LICENSE.md), which is what counts; this is a summary, not legal advice).

- **Free to use, change and share** for personal, educational, research and
  non-commercial purposes, including in open-source projects. Keep the attribution.
- **Commercial products may include it.** A company may build the database into a
  hardware or software product, sell that product, and sell support and services for it,
  as long as the database is a component of the product and not the thing being sold.
- **Not allowed without permission:** selling the database itself, selling access to
  it, charging for downloading it, repackaging it as a competing database product, or
  removing the attribution.
- **Attribution:** "Contains data from nfiop – NAND Flash IC Database.
  https://github.com/nfiop/nanddb".
- **The demo parser** (`parser/`) is separate software under the MIT license.

Some examples:

| Use | Allowed? |
|---|---|
| A university course or a research paper uses the data | Yes, with attribution |
| An open-source NAND tool ships the database | Yes, with attribution |
| A programmer vendor builds it into the software it sells with its hardware | Yes, with attribution |
| A company sells support for a product that contains it | Yes |
| Someone sells a "NAND specification database" subscription built from it | No, not without permission |
| Someone uploads it to a paid download site | No |

The reason for this license: collecting the datasheets and checking every value took a
lot of work, and it shouldn't be resold as it is by someone who added nothing. Using it
inside something useful, commercial or not, is exactly what it's for.
