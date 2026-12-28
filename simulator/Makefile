CFLAGS ?= -O3 -march=native -Wall

all: meshsim

%: %.c
	$(CC) $(CFLAGS) $< -o $@ -lm

clean:
	rm -f meshsim

.PHONY: all clean
