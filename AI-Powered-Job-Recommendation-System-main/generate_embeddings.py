from sentence_transformers import SentenceTransformer
import pandas as pd
import torch

# Load dataset
job_data = pd.read_csv('cleaned_job_dataset.csv')

# Use the 'combined' column for semantic encoding
job_texts = job_data['combined'].fillna('')

# Load pre-trained semantic model
model = SentenceTransformer('paraphrase-MiniLM-L6-v2')

# Encode all job descriptions
job_embeddings = model.encode(job_texts, convert_to_tensor=True, batch_size=8, show_progress_bar=True)

# Save the embeddings to disk (this will save embeddings as a tensor)
torch.save(job_embeddings, 'job_embeddings.pt')

print("Embeddings saved successfully.")
