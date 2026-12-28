CFLAGS ?= -O3 -march=native -Wall

all: meshsim meshsim_large

%: %.c
	$(CC) $(CFLAGS) $< -o $@ -lm

# The same for up to 1,500 nodes
meshsim_large: meshsim.c
	$(CC) $(CFLAGS) -DLARGE $< -o $@ -lm

clean:
	rm -f meshsim meshsim_large

.PHONY: all clean
