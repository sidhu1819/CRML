const mongoose = require('mongoose')

const ratingSchema = new mongoose.Schema(
  {
    // ── Core fields ────────────────────────────
    student_id : {
      type     : String,
      required : [true, 'Student ID is required'],
      trim     : true,
      uppercase: true,
      ref      : 'Student',
    },
    course_id : {
      type     : String,
      required : [true, 'Course ID is required'],
      trim     : true,
      uppercase: true,
      ref      : 'Course',
    },
    rating : {
      type     : Number,
      required : [true, 'Rating is required'],
      min      : [1,   'Rating must be at least 1'],
      max      : [5,   'Rating cannot exceed 5'],
    },

    // ── Optional context ───────────────────────
    review : {
      type      : String,
      trim      : true,
      maxlength : [500, 'Review cannot exceed 500 characters'],
      default   : '',
    },
    completed : {
      type    : Boolean,
      default : true,        // did the student finish the course?
    },
    difficulty_felt : {
      type    : Number,
      enum    : [1, 2, 3],   // what difficulty the student felt (vs labelled)
      default : null,
    },
  },
  {
    timestamps : true,
    toJSON : {
      transform (doc, ret) {
        delete ret.__v
        return ret
      }
    }
  }
)

// ── Compound index: one rating per student per course ──
ratingSchema.index(
  { student_id: 1, course_id: 1 },
  { unique: true, name: 'unique_student_course_rating' }
)

// ── Other useful indexes ───────────────────────
ratingSchema.index({ course_id  : 1 })
ratingSchema.index({ student_id : 1 })
ratingSchema.index({ rating     : -1 })
ratingSchema.index({ createdAt  : -1 })

// ── After saving a rating, update the Course's avg ──
ratingSchema.post('save', async function () {
  const Course = mongoose.model('Course')
  await Course.recalcRating(this.course_id)
})

// ── After deleting a rating, update the Course's avg ──
ratingSchema.post('findOneAndDelete', async function (doc) {
  if (doc) {
    const Course = mongoose.model('Course')
    await Course.recalcRating(doc.course_id)
  }
})

// ── Static: get all ratings for a student ──────
ratingSchema.statics.getStudentHistory = function (student_id) {
  return this.find({ student_id: student_id.toUpperCase() })
    .sort({ createdAt: -1 })
}

// ── Static: get all ratings for a course ───────
ratingSchema.statics.getCourseRatings = function (course_id) {
  return this.find({ course_id: course_id.toUpperCase() })
    .sort({ createdAt: -1 })
}

// ── Static: leaderboard — top-rated courses ────
ratingSchema.statics.getLeaderboard = function (limit = 10) {
  return this.aggregate([
    {
      $group: {
        _id        : '$course_id',
        avg_rating : { $avg: '$rating' },
        num_ratings: { $sum: 1 },
      }
    },
    { $match: { num_ratings: { $gte: 5 } } },   // min 5 ratings
    { $sort : { avg_rating: -1 } },
    { $limit: limit },
  ])
}

module.exports = mongoose.model('Rating', ratingSchema)