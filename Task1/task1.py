from collections import Counter

## Task 1
# Given two strings str1 and str2, and an integer k, the task is to check if str1 can be converted to str2 with exactly k operations.
def is_k_ostad(str1, str2, k):
    
    
    # Step 1: Check frequency of characters
    count1 = Counter(str1) #
    count2 = Counter(str2)
    
    # Step 2: Count the difference in character occurrences
    diff_count = sum((count1 - count2).values()) + sum((count2 - count1).values()) #
    
    # Step 3: Check if the difference is within the allowed operations
    return "Yes" if diff_count // 2 <= k else "No"

# Test cases
print(is_k_ostad("anagram", "grammar", 3))  # Output: Yes
print(is_k_ostad("ostad", "boss", 1))       # Output: No
