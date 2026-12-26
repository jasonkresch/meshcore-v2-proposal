CFLAGS ?= -O3 -march=native -Wall

meshsim: meshsim.c
	$(CC) $(CFLAGS) $< -o $@ -lm

clean:
	rm -f meshsim

.PHONY: clean
