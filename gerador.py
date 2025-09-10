class LinearCongruentialGenerator:
    def __init__(self, seed=1, a=1664525, c=1013904223, M=2**32):
        self.previous = seed
        self.a = a
        self.c = c
        self.M = M

    def NextRandom(self):
        self.previous = (self.a * self.previous + self.c) % self.M
        return self.previous / self.M


if __name__ == "__main__":
    lcg = LinearCongruentialGenerator(seed=42)

    N = 1000  # quantidade de números a gerar
    with open("numeros.txt", "w") as f:
        for _ in range(N):
            f.write(f"{lcg.NextRandom()}\n")

    print(f"{N} números gerados e salvos em 'numeros.txt'")
