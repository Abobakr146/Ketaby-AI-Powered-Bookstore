from semantic_search import semantic_search

results = semantic_search("I need books about thermal issues in manufacturing", top_k=5)

print(results)