CC = gcc
CFLAGS = -Wall -Wextra

all: system_test

system_test: system_test.c
	$(CC) $(CFLAGS) system_test.c -o system_test

clean:
	rm -f system_test