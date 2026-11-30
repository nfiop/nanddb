# Builds the demo and the QCBOR library it uses, from the QCBOR submodule
# (external/QCBOR). QCBOR is compiled into build/, so the submodule's own tree
# stays clean. ./build.sh fetches the submodule first, then runs this.
QCBOR_DIR    ?= external/QCBOR
BUILD        ?= build
CFLAGS       ?= -O2 -Wall -Wextra
QCBOR_CFLAGS ?= -Os

QCBOR_SRC := $(wildcard $(QCBOR_DIR)/src/*.c)
QCBOR_OBJ := $(patsubst $(QCBOR_DIR)/src/%.c,$(BUILD)/qcbor/%.o,$(QCBOR_SRC))

nanddb_parse: nanddb_parse.c $(BUILD)/libqcbor.a
	$(CC) $(CFLAGS) -I$(QCBOR_DIR)/inc -o $@ nanddb_parse.c $(BUILD)/libqcbor.a -lm

$(BUILD)/libqcbor.a: $(QCBOR_OBJ)
	$(AR) rcs $@ $^

$(BUILD)/qcbor/%.o: $(QCBOR_DIR)/src/%.c
	@mkdir -p $(@D)
	$(CC) $(QCBOR_CFLAGS) -I$(QCBOR_DIR)/inc -c -o $@ $<

clean:
	rm -rf nanddb_parse $(BUILD)

.PHONY: clean
