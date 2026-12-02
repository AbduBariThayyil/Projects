CC ?= gcc
CFLAGS ?= -std=c99 -D_POSIX_C_SOURCE=200809L -O2 -Wall -Wextra -Wpedantic $(shell pkg-config --cflags gtk+-3.0 gio-2.0 gio-unix-2.0)
LDFLAGS ?= $(shell pkg-config --libs gtk+-3.0 gio-2.0 gio-unix-2.0)

TARGET = sys-wifi
TEST_BIN = test_sys_wifi
PREFIX ?= $(HOME)/.local
BINDIR ?= $(PREFIX)/bin

all: $(TARGET)

$(TARGET): sys-wifi.c
	$(CC) $(CFLAGS) -o $(TARGET) sys-wifi.c $(LDFLAGS)

test: $(TARGET)
	$(CC) $(CFLAGS) -DSYS_WIFI_TEST=1 -o $(TEST_BIN) test_sys_wifi.c $(LDFLAGS)
	xvfb-run -a -s "-screen 0 1920x1080x24" ./$(TEST_BIN)
	rm -f $(TEST_BIN)

install: $(TARGET)
	install -d $(DESTDIR)$(BINDIR)
	install -m 755 $(TARGET) $(DESTDIR)$(BINDIR)/$(TARGET)

clean:
	rm -f $(TARGET) $(TEST_BIN)

.PHONY: all test install clean
