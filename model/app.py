from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, validator
import pandas as pd
import numpy as np
import pickle
import os
import time
import json
from datetime import datetime
from sklearn.metrics.pairwise import cosine_similarity

# ─────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────

BASE    = os.path.dirname(os.path.abspath(__file__))
TRAINED = os.path.join(BASE, "trained")
CLEAN   = os.path.join(BASE, "data", "cleaned")

# ─────────────────────────────────────────────
# 1. LOAD FINAL MODEL ON STARTUP
#    loads once when FastAPI starts —
#    never reloads per request
# ─────────────────────────────────────────────

print("="*60)
print("LOADING FINAL MODEL...")
print("="*60)

model_path = os.path.join(TRAINED, "final_model.pkl")

if not os.path.exists(model_path):
    raise FileNotFoundError(
        f"final_model.pkl not found at {model_path}\n"
        "Run model/notebooks/05_evaluate.py first."
    )

with open(model_path, 'rb') as f:
    MODEL = pickle.load(f)

# ── Unpack everything from the loaded model ──
courses          = MODEL['courses']
ratings          = MODEL['ratings']
students         = MODEL['students']
sparse_matrix    = MODEL['sparse_matrix']
user_ids         = MODEL['user_ids']
user_to_idx      = MODEL['user_to_idx']
idx_to_course    = MODEL['idx_to_course']
vectorizer       = MODEL['vectorizer']
tfidf_matrix     = MODEL['tfidf_matrix']
cosine_sim       = MODEL['cosine_sim']
content_index    = MODEL['content_index']
course_id_to_idx = MODEL['course_id_to_idx']
metadata         = MODEL['metadata']

# ── Lookup helpers (built once at startup) ──
id_to_name       = dict(zip(courses['course_id'], courses['course_name']))
id_to_difficulty = dict(zip(courses['course_id'], courses['difficulty_num']))
id_to_rating     = dict(zip(courses['course_id'], courses['rating']))
id_to_skills     = dict(zip(courses['course_id'], courses['skills'].fillna('')))
id_to_desc       = dict(zip(courses['course_id'],
                            courses['description'].fillna('')))

print(f"Model loaded successfully.")
print(f"  Courses  : {metadata['n_courses']}")
print(f"  Users    : {metadata['n_users']}")
print(f"  Ratings  : {metadata['n_ratings']}")
print(f"  RMSE     : {metadata['rmse']}")
print(f"  Version  : {metadata['version']}")

# ─────────────────────────────────────────────
# 2. FASTAPI APP SETUP
# ─────────────────────────────────────────────

app = FastAPI(
    title       = "Course Recommender ML API",
    description = "Hybrid collaborative + content-based course recommender for ANITS campus",
    version     = metadata['version'],
)

# Allow requests from React (port 3000) and Node.js (port 5000)
app.add_middleware(
    CORSMiddleware,
    allow_origins     = [
        "http://localhost:3000",
        "http://localhost:5000",
        "https://your-render-app.onrender.com",
    ],
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)

# ─────────────────────────────────────────────
# 3. REQUEST / RESPONSE SCHEMAS
# ─────────────────────────────────────────────

class StudentInput(BaseModel):
    student_id  : str                    = Field(...,  example="ANITS20240001")
    branch      : str                    = Field(...,  example="CSE")
    cgpa        : float                  = Field(...,  ge=0.0, le=10.0, example=8.5)
    interests   : list[str]              = Field(...,  example=["python", "machine learning"])
    top_n       : int                    = Field(10,   ge=1,  le=50)

    @validator('branch')
    def branch_must_be_valid(cls, v):
        valid = ['CSE', 'CSE-DS', 'ECE', 'EEE', 'MECH', 'CIVIL', 'IT']
        if v.upper() not in valid:
            raise ValueError(f"branch must be one of {valid}")
        return v.upper()

    @validator('interests')
    def interests_not_empty(cls, v):
        if len(v) == 0:
            raise ValueError("interests list cannot be empty")
        # Clean each interest string
        return [i.strip().lower() for i in v if i.strip()]


class CourseRecommendation(BaseModel):
    course_id     : str
    course_name   : str
    difficulty    : int
    avg_rating    : float
    skills        : str
    description   : str
    match_score   : float
    content_score : float
    collab_score  : float
    reason        : str       # human-readable explanation


class RecommendResponse(BaseModel):
    student_id      : str
    strategy        : str
    count           : int
    recommendations : list[CourseRecommendation]
    meta            : dict


# ─────────────────────────────────────────────
# 4. CORE RECOMMENDER LOGIC
#    (same engine as recommender.py,
#     self-contained here so app.py is standalone)
# ─────────────────────────────────────────────

def _popularity_scores(top_n=50):
    stats = (
        ratings.groupby('course_id')['rating']
        .agg(num_ratings='count', avg_rating='mean')
        .reset_index()
    )
    m = 10
    C = ratings['rating'].mean()
    stats['score'] = (
        (stats['num_ratings'] * stats['avg_rating'] + m * C)
        / (stats['num_ratings'] + m)
    )
    return (
        stats.sort_values('score', ascending=False)
        .head(top_n)
        .merge(courses[['course_id','course_name',
                        'difficulty_num','rating',
                        'skills','description']],
               on='course_id', how='left')
    )


def _content_scores_from_courses(liked_ids, exclude_ids, top_n=50):
    exclude_ids = set(exclude_ids)
    all_scores  = {}
    for cid in liked_ids:
        if cid not in course_id_to_idx:
            continue
        idx     = course_id_to_idx[cid]
        sim_row = cosine_sim[idx]
        for i, score in enumerate(sim_row):
            target = idx_to_course.get(i)
            if target and target not in exclude_ids and target != cid:
                all_scores[target] = max(
                    all_scores.get(target, 0), float(score)
                )
    if not all_scores:
        return pd.DataFrame()
    result = (
        pd.DataFrame([
            {'course_id': k, 'score': v}
            for k, v in all_scores.items()
        ])
        .sort_values('score', ascending=False)
        .head(top_n)
        .merge(courses[['course_id','course_name',
                        'difficulty_num','rating',
                        'skills','description']],
               on='course_id', how='left')
    )
    result['source'] = 'content'
    return result


def _content_scores_from_interests(interests, exclude_ids, top_n=50):
    exclude_ids = set(exclude_ids)
    query_vec   = vectorizer.transform([' '.join(interests)])
    sim_scores  = cosine_similarity(query_vec, tfidf_matrix).flatten()
    top_idx     = sim_scores.argsort()[::-1]
    results     = []
    for i in top_idx:
        cid = courses.iloc[i]['course_id']
        if cid in exclude_ids:
            continue
        score = float(sim_scores[i])
        if score <= 0:
            break
        results.append({'course_id': cid, 'score': score})
        if len(results) >= top_n:
            break
    if not results:
        return pd.DataFrame()
    result = (
        pd.DataFrame(results)
        .merge(courses[['course_id','course_name',
                        'difficulty_num','rating',
                        'skills','description']],
               on='course_id', how='left')
    )
    result['source'] = 'content_interests'
    return result


def _collab_scores(user_id, exclude_ids, top_n=50):
    exclude_ids = set(exclude_ids)
    if user_id not in user_to_idx:
        return pd.DataFrame()
    user_idx     = user_to_idx[user_id]
    similarities = cosine_similarity(
        sparse_matrix[user_idx], sparse_matrix
    ).flatten()
    similar_idxs = similarities.argsort()[::-1][1:21]
    course_scores = {}
    for sim_idx in similar_idxs:
        sim_score   = float(similarities[sim_idx])
        if sim_score <= 0:
            continue
        sim_user_id = user_ids[sim_idx]
        sim_ratings = ratings[ratings['user_id'] == sim_user_id]
        for _, row in sim_ratings.iterrows():
            cid = row['course_id']
            if cid in exclude_ids:
                continue
            weighted = float(row['rating']) * sim_score
            if cid in course_scores:
                course_scores[cid]['ws'] += weighted
                course_scores[cid]['ss'] += sim_score
            else:
                course_scores[cid] = {'ws': weighted, 'ss': sim_score}
    if not course_scores:
        return pd.DataFrame()
    records = [
        {'course_id': k, 'score': v['ws'] / v['ss']}
        for k, v in course_scores.items()
    ]
    result = (
        pd.DataFrame(records)
        .sort_values('score', ascending=False)
        .head(top_n)
        .merge(courses[['course_id','course_name',
                        'difficulty_num','rating',
                        'skills','description']],
               on='course_id', how='left')
    )
    result['source'] = 'collaborative'
    return result


def _normalize(series):
    mn, mx = series.min(), series.max()
    if mx == mn:
        return pd.Series([1.0] * len(series), index=series.index)
    return (series - mn) / (mx - mn)


def _difficulty_penalty(df, cgpa):
    if df.empty:
        return df
    df = df.copy()
    def pen(row):
        d = row.get('difficulty_num', 2)
        s = row.get('score', 0)
        if cgpa < 6.5 and d == 3:   return s * 0.6
        if cgpa > 8.5 and d == 1:   return s * 0.8
        return s
    df['score'] = df.apply(pen, axis=1)
    return df


def _blend(content_df, collab_df, cgpa,
           wc, wk, exclude_ids, top_n, strategy):
    all_ids = set()
    if not content_df.empty:
        all_ids.update(content_df['course_id'])
    if not collab_df.empty:
        all_ids.update(collab_df['course_id'])
    if not all_ids:
        pop = _popularity_scores(top_n)
        pop['score']         = _normalize(pop['score'])
        pop['content_score'] = 0.0
        pop['collab_score']  = 0.0
        return pop, 'blend_fallback_popularity'

    clookup = {}
    if not content_df.empty:
        content_df['score'] = _normalize(content_df['score'])
        clookup = dict(zip(content_df['course_id'], content_df['score']))

    klookup = {}
    if not collab_df.empty:
        collab_df['score'] = _normalize(collab_df['score'])
        klookup = dict(zip(collab_df['course_id'], collab_df['score']))

    records = [
        {
            'course_id'     : cid,
            'score'         : wc * clookup.get(cid, 0) + wk * klookup.get(cid, 0),
            'content_score' : round(clookup.get(cid, 0), 4),
            'collab_score'  : round(klookup.get(cid, 0), 4),
        }
        for cid in all_ids
    ]

    blended = (
        pd.DataFrame(records)
        .merge(courses[['course_id','course_name',
                        'difficulty_num','rating',
                        'skills','description']],
               on='course_id', how='left')
    )
    blended = _difficulty_penalty(blended, cgpa)
    blended = blended.sort_values('score', ascending=False)
    return blended.head(top_n), strategy


def _detect_stage(user_id):
    user_ratings = ratings[ratings['user_id'] == user_id]
    n            = len(user_ratings)
    in_db        = not students[students['student_id'] == user_id].empty
    if   n >= 5 : stage = 'full'
    elif n >= 1 : stage = 'partial'
    elif in_db  : stage = 'cold'
    else        : stage = 'unknown'
    return stage, n, user_ratings['course_id'].tolist()


def _build_reason(row, strategy):
    """Build a human-readable explanation for each recommendation."""
    name       = str(row.get('course_name', ''))[:40]
    difficulty = {1: 'beginner', 2: 'intermediate', 3: 'advanced'}.get(
        int(row.get('difficulty_num', 2)), 'intermediate'
    )
    c_score = float(row.get('content_score', 0))
    k_score = float(row.get('collab_score',  0))

    if strategy == 'popularity_fallback':
        return f"Highly rated by students across all branches"
    if strategy == 'cold_start_interests':
        return f"Matches your interests — {difficulty} level"
    if strategy == 'cold_start_popularity':
        return f"Top-rated {difficulty} course on campus"
    if 'partial' in strategy:
        return f"Similar to courses you liked — {difficulty} level"
    if c_score > k_score:
        return f"Strong content match ({difficulty}) — similar to your history"
    return f"Students like you rated this highly ({difficulty} level)"


def run_recommender(data: StudentInput):
    """Main pipeline — called by the /recommend endpoint."""
    stage, n_ratings, rated_ids = _detect_stage(data.student_id)

    # ── Unknown ──────────────────────────────────────
    if stage == 'unknown':
        pop            = _popularity_scores(data.top_n * 2)
        pop            = _difficulty_penalty(pop, data.cgpa)
        pop['score']   = _normalize(pop['score'])
        pop['content_score'] = 0.0
        pop['collab_score']  = 0.0
        return pop.head(data.top_n), 'popularity_fallback', n_ratings

    # ── Cold start ───────────────────────────────────
    if stage == 'cold':
        if data.interests:
            content = _content_scores_from_interests(
                data.interests, rated_ids, data.top_n * 2
            )
            content = _difficulty_penalty(content, data.cgpa)
            if not content.empty:
                content['score']         = _normalize(content['score'])
                content['content_score'] = content['score']
                content['collab_score']  = 0.0
                return content.head(data.top_n), 'cold_start_interests', n_ratings
        pop          = _popularity_scores(data.top_n * 2)
        pop          = _difficulty_penalty(pop, data.cgpa)
        pop['score'] = _normalize(pop['score'])
        pop['content_score'] = 0.0
        pop['collab_score']  = 0.0
        return pop.head(data.top_n), 'cold_start_popularity', n_ratings

    # ── Partial ──────────────────────────────────────
    if stage == 'partial':
        liked = (
            ratings[
                (ratings['user_id'] == data.student_id) &
                (ratings['rating']  >= 3.5)
            ]['course_id'].tolist() or rated_ids
        )
        content = _content_scores_from_courses(liked, rated_ids, data.top_n * 3)
        collab  = _collab_scores(data.student_id, rated_ids, data.top_n * 3)
        if data.interests:
            ic = _content_scores_from_interests(
                data.interests, rated_ids, data.top_n * 2
            )
            if not ic.empty:
                content = pd.concat([content, ic], ignore_index=True)
                content = (
                    content.groupby('course_id')
                    .agg({'score': 'max', 'course_name': 'first',
                          'difficulty_num': 'first', 'rating': 'first',
                          'skills': 'first', 'description': 'first',
                          'source': 'first'})
                    .reset_index()
                )
        df, strategy = _blend(
            content, collab, data.cgpa,
            wc=0.7, wk=0.3,
            exclude_ids=rated_ids,
            top_n=data.top_n,
            strategy='partial_content_heavy'
        )
        return df, strategy, n_ratings

    # ── Full hybrid ──────────────────────────────────
    liked = (
        ratings[
            (ratings['user_id'] == data.student_id) &
            (ratings['rating']  >= 4.0)
        ]['course_id'].tolist() or rated_ids[:5]
    )
    content = _content_scores_from_courses(liked, rated_ids, data.top_n * 3)
    collab  = _collab_scores(data.student_id, rated_ids, data.top_n * 3)
    df, strategy = _blend(
        content, collab, data.cgpa,
        wc=0.4, wk=0.6,
        exclude_ids=rated_ids,
        top_n=data.top_n,
        strategy='full_hybrid'
    )
    return df, strategy, n_ratings


# ─────────────────────────────────────────────
# 5. API ROUTES
# ─────────────────────────────────────────────

# ── GET /health ──────────────────────────────
@app.get("/health")
def health():
    """Render calls this every 30s to check the service is alive."""
    return {
        "status"    : "ok",
        "timestamp" : datetime.utcnow().isoformat(),
        "model"     : {
            "version"   : metadata['version'],
            "n_courses" : metadata['n_courses'],
            "n_users"   : metadata['n_users'],
            "rmse"      : metadata['rmse'],
        }
    }


# ── GET /courses ─────────────────────────────
@app.get("/courses")
def get_courses(limit: int = 20, difficulty: int = None):
    """
    Return a list of courses from the catalogue.
    Used by React to show the browse page.
    """
    df = courses.copy()
    if difficulty:
        df = df[df['difficulty_num'] == difficulty]
    df = df[['course_id','course_name','difficulty_num','rating','skills']].head(limit)
    return {"courses": df.to_dict('records'), "count": len(df)}


# ── GET /student/{student_id} ─────────────────
@app.get("/student/{student_id}")
def get_student_profile(student_id: str):
    """
    Return a student's profile + their rating history.
    Used by React dashboard to show past courses.
    """
    student_row = students[students['student_id'] == student_id]
    if student_row.empty:
        raise HTTPException(status_code=404, detail=f"Student {student_id} not found")

    student_data = student_row.iloc[0].to_dict()

    # Get their ratings with course names
    user_ratings = ratings[ratings['user_id'] == student_id]
    history = (
        user_ratings
        .merge(courses[['course_id','course_name','difficulty_num']], on='course_id')
        [['course_id','course_name','difficulty_num','rating']]
        .sort_values('rating', ascending=False)
        .to_dict('records')
    )

    return {
        "student"      : student_data,
        "rating_count" : len(history),
        "history"      : history,
    }


# ── POST /recommend ───────────────────────────
@app.post("/recommend", response_model=RecommendResponse)
def recommend(data: StudentInput):
    """
    Main endpoint — returns top-N personalised course recommendations.

    Request body:
    {
        "student_id" : "ANITS20240001",
        "branch"     : "CSE",
        "cgpa"       : 8.5,
        "interests"  : ["python", "machine learning"],
        "top_n"      : 10
    }
    """
    start = time.time()

    try:
        df, strategy, n_ratings = run_recommender(data)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Recommender error: {str(e)}"
        )

    if df.empty:
        raise HTTPException(
            status_code=404,
            detail="No recommendations found for this student profile."
        )

    # Build recommendation list
    recs = []
    for _, row in df.iterrows():
        recs.append(CourseRecommendation(
            course_id     = str(row.get('course_id',    '')),
            course_name   = str(row.get('course_name',  '')),
            difficulty    = int(row.get('difficulty_num', 2)),
            avg_rating    = round(float(row.get('rating', 0)), 2),
            skills        = str(row.get('skills',       '')),
            description   = str(row.get('description',  ''))[:300],
            match_score   = round(float(row.get('score',         0)), 4),
            content_score = round(float(row.get('content_score', 0)), 4),
            collab_score  = round(float(row.get('collab_score',  0)), 4),
            reason        = _build_reason(row, strategy),
        ))

    elapsed = round(time.time() - start, 3)

    return RecommendResponse(
        student_id      = data.student_id,
        strategy        = strategy,
        count           = len(recs),
        recommendations = recs,
        meta = {
            "n_ratings_by_student" : n_ratings,
            "cgpa"                 : data.cgpa,
            "branch"               : data.branch,
            "interests"            : data.interests,
            "response_time_s"      : elapsed,
            "model_version"        : metadata['version'],
        }
    )


# ── POST /rate ────────────────────────────────
@app.post("/rate")
def submit_rating(student_id: str, course_id: str, rating: float):
    """
    Student submits a rating for a course they completed.
    Appends to ratings CSV — model retrains weekly via cron.
    """
    global ratings

    if rating < 1.0 or rating > 5.0:
        raise HTTPException(status_code=400, detail="Rating must be between 1 and 5")

    if course_id not in set(courses['course_id']):
        raise HTTPException(status_code=404, detail=f"Course {course_id} not found")

    # Check for duplicate rating
    existing = ratings[
        (ratings['user_id']   == student_id) &
        (ratings['course_id'] == course_id)
    ]
    if not existing.empty:
        raise HTTPException(
            status_code=409,
            detail="Student has already rated this course"
        )

    # Append new rating
    new_row = pd.DataFrame([{
        'user_id'   : student_id,
        'course_id' : course_id,
        'rating'    : rating,
    }])
    ratings = pd.concat([ratings, new_row], ignore_index=True)

    # Persist to CSV so it survives restarts
    ratings.to_csv(os.path.join(CLEAN, "ratings_all.csv"), index=False)

    return {
        "status"     : "rating saved",
        "student_id" : student_id,
        "course_id"  : course_id,
        "rating"     : rating,
    }


# ── GET /stats ────────────────────────────────
@app.get("/stats")
def get_stats():
    """Quick stats for the admin dashboard."""
    return {
        "total_courses"  : len(courses),
        "total_students" : len(students),
        "total_ratings"  : len(ratings),
        "avg_rating"     : round(float(ratings['rating'].mean()), 2),
        "model_version"  : metadata['version'],
        "eval_report"    : MODEL.get('eval_report', {}),
    }


# ─────────────────────────────────────────────
# 6. RUN
# ─────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)