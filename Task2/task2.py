def encrypt(s):
    compressed = []
    i = 0
    while i < len(s):
        count = 1
        while i + 1 < len(s) and s[i] == s[i + 1]:
            count += 1
            i += 1
        compressed.append(f"{s[i]}{count}")
        i += 1
    return ''.join(compressed)[::-1]  # Reverse the compressed string

def decrypt(encrypted):
    original = []
    reversed_str = encrypted[::-1]  # Reverse back the encrypted string
    i = 0
    while i < len(reversed_str):
        char = reversed_str[i]
        count = 0
        i += 1
        while i < len(reversed_str) and reversed_str[i].isdigit():
            count = count * 10 + int(reversed_str[i])  # Handle multi-digit counts
            i += 1
        original.append(char * count)
    return ''.join(original)

# Test cases
s1 = "aaaaaaaaaaa"
encrypted1 = encrypt(s1)
decrypted1 = decrypt(encrypted1)
print(f"Input: {s1}, Encrypted: {encrypted1}, Decrypted: {decrypted1}")  # Output: "11a"

s2 = "ostad"
encrypted2 = encrypt(s2)
decrypted2 = decrypt(encrypted2)
print(f"Input: {s2}, Encrypted: {encrypted2}, Decrypted: {decrypted2}")  # Output: "1d1a1t1s1o"
