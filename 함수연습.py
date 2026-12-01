def union(*ar):
    result = []
    for lst in ar:
        for item in lst:
            if item not in result:
                result.append(item)
    return result

print(union("HAM","EGG"))
print(union("HAM","EGG","SPAM"))

def add(a, b):
    return a + b

result = add(3, 4)
print(result)
