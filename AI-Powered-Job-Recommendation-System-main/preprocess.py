import pandas as pd

# Load the dataset
df = pd.read_csv("job_dataset.csv")

print("Original dataset shape:", df.shape)
print(df.head())

# Replace nulls in selected columns
columns_to_check = ['Job Title', 'Required Skills', 'Industry', 'Company', 'Location', 'Experience', 'Salary']
for col in columns_to_check:
    if col in df.columns:
        df[col] = df[col].fillna('')

# Combine relevant fields into one lowercase string
df['combined'] = (
    df['Job Title'] + ' ' +
    df['Required Skills'] + ' ' +
    df['Industry']
).str.lower()

# Drop duplicates
df.drop_duplicates(subset='combined', inplace=True)

# Save cleaned file
df.to_csv("cleaned_job_dataset.csv", index=False)

print("Cleaned dataset shape:", df.shape)

