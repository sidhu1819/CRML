const mongoose = require('mongoose')
const bcrypt   = require('bcryptjs')

const studentSchema = new mongoose.Schema(
  {
    // ── Identity ───────────────────────────────
    student_id : {
      type      : String,
      required  : [true, 'Student ID is required'],
      unique    : true,
      trim      : true,
      uppercase : true,
      match     : [/^[A-Z0-9]+$/, 'Student ID must be alphanumeric'],
    },
    name : {
      type     : String,
      required : [true, 'Name is required'],
      trim     : true,
      minlength: [2, 'Name must be at least 2 characters'],
    },
    email : {
      type      : String,
      required  : [true, 'Email is required'],
      unique    : true,
      lowercase : true,
      trim      : true,
      match     : [/^\S+@\S+\.\S+$/, 'Enter a valid email address'],
    },
    password : {
      type      : String,
      required  : [true, 'Password is required'],
      minlength : [6, 'Password must be at least 6 characters'],
      select    : false,   // never return password in queries by default
    },

    // ── Academic profile ───────────────────────
    branch : {
      type     : String,
      required : [true, 'Branch is required'],
      enum     : {
        values  : ['CSE', 'CSE-DS', 'ECE', 'EEE', 'MECH', 'CIVIL', 'IT'],
        message : '{VALUE} is not a valid branch',
      },
      default  : 'CSE',
    },
    year : {
      type    : Number,
      min     : [1, 'Year must be between 1 and 4'],
      max     : [4, 'Year must be between 1 and 4'],
      default : 1,
    },
    cgpa : {
      type    : Number,
      min     : [0,  'CGPA cannot be less than 0'],
      max     : [10, 'CGPA cannot be more than 10'],
      default : 7.0,
    },
    roll_number : {
      type  : String,
      trim  : true,
      default: '',
    },

    // ── ML inputs ──────────────────────────────
    interests : {
      type    : [String],
      default : [],
      set     : (arr) => arr.map(i => i.trim().toLowerCase()),
    },

    // ── Course activity ────────────────────────
    saved_courses : {
      type    : [String],   // array of course_ids
      default : [],
    },
    completed_courses : {
      type    : [String],   // array of course_ids
      default : [],
    },

    // ── Account status ─────────────────────────
    is_active : {
      type    : Boolean,
      default : true,
    },
    last_login : {
      type    : Date,
      default : null,
    },
  },
  {
    timestamps : true,      // adds createdAt and updatedAt automatically
    toJSON     : {
      transform (doc, ret) {
        delete ret.password   // extra safety — never leak password in JSON
        delete ret.__v
        return ret
      }
    }
  }
)


// ── Hash password before save ──────────────────
studentSchema.pre('save', async function () {

  if (!this.isModified('password')) return

  const salt = await bcrypt.genSalt(10)
  this.password = await bcrypt.hash(this.password, salt)

})

// ── Instance method: check password ───────────
studentSchema.methods.matchPassword = async function (entered) {
  return bcrypt.compare(entered, this.password)
}

// ── Instance method: update last login ────────
studentSchema.methods.updateLastLogin = function () {
  this.last_login = new Date()
  return this.save()
}

// ── Static method: find by student_id ─────────
studentSchema.statics.findByStudentId = function (student_id) {
  return this.findOne({ student_id: student_id.toUpperCase() })
}

module.exports = mongoose.model('Student', studentSchema)