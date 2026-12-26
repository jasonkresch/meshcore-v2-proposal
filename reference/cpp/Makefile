CXXFLAGS ?= -std=c++11 -O2 -Wall -Wextra

test: test_mcv2
	./test_mcv2

test_mcv2: test_mcv2.cpp $(wildcard *.h) $(wildcard host/*.h)
	$(CXX) $(CXXFLAGS) -Ihost test_mcv2.cpp -o $@

clean:
	rm -f test_mcv2

.PHONY: test clean
