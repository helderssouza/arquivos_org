from typing import List, Dict, Tuple
from .providers import FileInfo

def find_duplicates(items: List[FileInfo]) -> Dict[str, List[FileInfo]]:
    by_hash = {}
    for i in items:
        # Avoid grouping items with empty hash_values (like some OneDrive folders if leaked)
        if i.hash_value:
            by_hash.setdefault(i.hash_value, []).append(i)
    return {h: lst for h, lst in by_hash.items() if len(lst) > 1}

def compare_sources(items: List[FileInfo], source_a, source_b) -> Tuple[List[FileInfo], List[FileInfo]]:
    # Compare matching relpath/names or file hashes. 
    # For different clouds, comparing purely by name and size might be safer since hashes differ.
    a_keys = { (i.relpath, i.size) for i in items if i.source == source_a}
    b_keys = { (i.relpath, i.size) for i in items if i.source == source_b}
    only_a = [i for i in items if i.source == source_a and (i.relpath, i.size) not in b_keys]
    only_b = [i for i in items if i.source == source_b and (i.relpath, i.size) not in a_keys]
    return only_a, only_b