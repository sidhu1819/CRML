const mongoose = require('mongoose')

const courseSchema = new mongoose.Schema(
  {
    // ── Identity ───────────────────────────────
    course_id : {
      type     : String,
      required : [true, 'Course ID is required'],
      unique   : true,
      trim     : true,
      uppercase: true,
    },
    course_name : {
      type     : String,
      required : [true, 'Course name is required'],
      trim     : true,
    },
    institution : {
      type    : String,
      trim    : true,
      default : '',
    },
    url : {
      type    : String,
      trim    : true,
      default : '',
    },
    source : {
      type    : String,
      enum    : ['coursera', 'edx', 'synthetic', 'manual'],
      default : 'coursera',
    },

    // ── Content ────────────────────────────────
    description : {
      type    : String,
      trim    : true,
      default : '',
    },
    skills : {
      type    : [String],
      default : [],
      set     : (arr) => {
        // accept both array and comma-separated string
        if (typeof arr === 'string') {
          return arr.split(',').map(s => s.trim().toLowerCase()).filter(Boolean)
        }
        return arr.map(s => s.trim().toLowerCase())
      },
    },

    // ── Difficulty ─────────────────────────────
    difficulty : {
      type    : String,
      enum    : ['Beginner', 'Intermediate', 'Advanced', 'Mixed'],
      default : 'Intermediate',
    },
    difficulty_num : {
      type    : Number,
      enum    : {
        values  : [1, 2, 3],
        message : 'difficulty_num must be 1 (beginner), 2 (intermediate), or 3 (advanced)',
      },
      default : 2,
    },

    // ── Ratings ────────────────────────────────
    avg_rating : {
      type    : Number,
      min     : 0,
      max     : 5,
      default : 0,
    },
    num_ratings : {
      type    : Number,
      min     : 0,
      default : 0,
    },

    // ── Metadata ───────────────────────────────
    is_active : {
      type    : Boolean,
      default : true,
    },
    tags : {
      type    : [String],
      default : [],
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

// ── Indexes ────────────────────────────────────
courseSchema.index({ course_id    : 1 })
courseSchema.index({ course_name  : 'text', description: 'text' }) // full-text search
courseSchema.index({ difficulty_num: 1 })
courseSchema.index({ avg_rating   : -1 })
courseSchema.index({ skills       : 1 })

// ── Keep avg_rating and num_ratings in sync ────
// Call this after inserting or updating a Rating document
courseSchema.statics.recalcRating = async function (course_id) {
  const Rating = mongoose.model('Rating')

  const stats = await Rating.aggregate([
    { $match : { course_id } },
    {
      $group: {
        _id        : '$course_id',
        avg_rating : { $avg: '$rating' },
        num_ratings: { $sum: 1 },
      }
    }
  ])

  if (stats.length > 0) {
    await this.findOneAndUpdate(
      { course_id },
      {
        avg_rating  : Math.round(stats[0].avg_rating  * 100) / 100,
        num_ratings : stats[0].num_ratings,
      }
    )
  }
}

// ── Static: get top-rated courses ─────────────
courseSchema.statics.getTopRated = function (limit = 10, difficulty = null) {
  const query = difficulty ? { difficulty_num: difficulty } : {}
  return this.find({ ...query, is_active: true })
    .sort({ avg_rating: -1, num_ratings: -1 })
    .limit(limit)
    .select('course_id course_name difficulty_num avg_rating num_ratings skills')
}

// ── Static: search by skills ───────────────────
courseSchema.statics.findBySkill = function (skill) {
  return this.find({
    skills    : { $in: [skill.toLowerCase()] },
    is_active : true,
  })
}

// ── Virtual: difficulty label ──────────────────
courseSchema.virtual('difficulty_label').get(function () {
  const map = { 1: 'Beginner', 2: 'Intermediate', 3: 'Advanced' }
  return map[this.difficulty_num] || 'Intermediate'
})

module.exports = mongoose.model('Course', courseSchema)