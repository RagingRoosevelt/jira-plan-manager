import csv
import re

input_file = r"C:\Users\LINDSET\Downloads\pi-33 feature team.csv"


def convert_list_markers(text):
    """Convert Jira wiki list markers (#, *, ##, #*, etc.) to bullet lists with indentation."""
    lines = text.split('\n')
    result = []
    for line in lines:
        m = re.match(r'^([#*]+)\s*(.*)', line)
        if m:
            depth = len(m.group(1)) - 1
            content = m.group(2)
            indent = '    ' * depth
            result.append(f'{indent}• {content}')
        else:
            result.append(line)
    return '\n'.join(result)


with open(input_file, 'r', encoding='utf-8') as f:
    reader = csv.reader(f)
    rows = list(reader)

header = rows[0]
ac_idx = header.index('customfield_12218')

changed = 0
for i, row in enumerate(rows[1:], start=1):
    if len(row) <= ac_idx:
        continue
    ac_text = row[ac_idx]
    if not ac_text.strip():
        continue
    new_text = convert_list_markers(ac_text)
    if new_text != ac_text:
        row[ac_idx] = new_text
        changed += 1
        print(f"  Row {i}: {row[0]} - formatted AC")

print(f"\nTotal changed: {changed}")

with open(input_file, 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerows(rows)

print("Done.")
