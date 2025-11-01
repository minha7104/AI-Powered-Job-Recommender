import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Load the cleaned dataset
df = pd.read_csv("cleaned_job_dataset.csv")

# TF-IDF Vectorizer on the 'combined' column
tfidf = TfidfVectorizer(stop_words='english')
tfidf_matrix = tfidf.fit_transform(df['combined'])

# Recommendation function
def recommend_jobs(user_input, top_n=5):
    user_input = user_input.lower()
    user_vec = tfidf.transform([user_input])
    similarity = cosine_similarity(user_vec, tfidf_matrix)
    indices = similarity[0].argsort()[-top_n:][::-1]
    
    return df.iloc[indices][['Job Title', 'Company', 'Location', 'Industry', 'Required Skills']]

# Example usage
if __name__ == "__main__":
    user_query = input("Enter your skills or interest (e.g., 'python data science healthcare'): ")
    recommendations = recommend_jobs(user_query)
    print("\nTop Job Recommendations:\n")
    print(recommendations.to_string(index=False))
