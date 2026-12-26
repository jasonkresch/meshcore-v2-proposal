CFLAGS ?= -O3 -march=native -Wall

all: meshsim switching

%: %.c
	$(CC) $(CFLAGS) $< -o $@ -lm

clean:
	rm -f meshsim switching

.PHONY: all clean
