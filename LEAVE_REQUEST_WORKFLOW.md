# Leave Request Workflow Guide

## Overview
Leave requests follow a 3-stage approval process: **Advisor → HOD → Warden**

## Complete Workflow

### Stage 1: ADVISOR APPROVAL
**Who acts:** Faculty Advisor
**What they see:** Requests with status `Advisor: Pending`
**What they do:** Approve or Reject

**Request automatically moves to:** Advisor Approved (if approved)

---

### Stage 2: HOD APPROVAL
**Who acts:** Head of Department (HOD)
**What they see:** Requests where:
- Advisor Status: **APPROVED** ✓
- HOD Status: **PENDING** ⏳

**What they do:** Approve or Reject

**Request automatically moves to:** HOD Approved (if approved)

---

### Stage 3: WARDEN APPROVAL (Your Stage!)
**Who acts:** Warden
**What they see:** Requests where:
- Advisor Status: **APPROVED** ✓
- HOD Status: **APPROVED** ✓
- Warden Status: **PENDING** ⏳

**What they do:** Approve or Reject
- If **Approved**: Student can download QR receipt, parents notified
- If **Rejected**: Student notified of rejection

---

## Why Leave Requests Don't Show in Warden Queue

### ❌ Request NOT Visible to Warden if:
1. **Advisor hasn't approved yet**
   - Status: `Advisor: Pending` 
   - You'll see it in "Awaiting Advisor Approval" section

2. **HOD hasn't approved yet**
   - Status: `Advisor: Approved, HOD: Pending`
   - You'll see it in "Awaiting HOD Approval" section

3. **Student not assigned to your hostel**
   - The student's warden field must match your user account

### ✅ Request VISIBLE to Warden if:
- Status: `Advisor: Approved, HOD: Approved, Warden: Pending`
- Section: **"Ready for Your Approval"** (top of page)
- Action Available: Approve or Reject buttons

---

## New Warden Dashboard Sections

The Warden Leave Queue now shows THREE sections:

### 1. ⭐ Ready for Your Approval (ACTIONABLE)
- Shows only requests ready for warden to approve/reject
- Full action buttons available

### 2. ⏳ Awaiting HOD Approval (INFO ONLY)
- Requests that passed advisor but waiting for HOD
- Shown with orange "Pending HOD" badge
- No action buttons

### 3. ⏳ Awaiting Advisor Approval (INFO ONLY)
- Requests still with advisor
- Shown with purple "Pending Advisor" badge
- No action buttons

---

## Testing the Complete Flow

### Step 1: Student Submits Leave Request
```
Login as: student1 / Student@123
Navigate: Request Leave Pass → Submit
Status: Advisor pending, HOD pending, Warden pending
```

### Step 2: Advisor Approves
```
Login as: advisor1 / Advisor@123
Go to: Pending Leave Requests
Select: student1's request → Approve
Status: Advisor approved, HOD pending, Warden pending
```

### Step 3: HOD Approves
```
Login as: hod1 / HOD@123
Go to: Pending Leave Requests
Select: student1's request → Approve
Status: Advisor approved, HOD approved, Warden PENDING
```

### Step 4: Warden Approves ✓
```
Login as: warden1 / Warden@123
Go to: Leave Requests
You'll see: Request in "Ready for Your Approval" section
Select: student1's request → Approve
Status: All APPROVED ✓
```

### Step 5: Student Downloads Receipt
```
Login as: student1 / Student@123
Go to: Download Receipt
You'll see: QR code receipt ready to download
```

---

## Common Issues & Solutions

| Issue | Cause | Solution |
|-------|-------|----------|
| "Request not in warden queue" | Advisor/HOD hasn't approved yet | Check "Awaiting HOD Approval" or "Awaiting Advisor Approval" sections |
| "Can't find student requests" | Student assigned to different warden | Verify student's warden assignment matches your user |
| "No requests at all" | No one submitted yet | Ask student to create a leave request first |
| "Request disappeared" | Someone else approved/rejected it | Check if warden_status changed to APPROVED/REJECTED |

---

## Database Fields Reference

Each leave request has these approval status fields:

```
LeaveRequest {
  student: User (FK)
  reason: String
  start_date: Date
  end_date: Date
  
  advisor_status: PENDING | APPROVED | REJECTED
  hod_status: PENDING | APPROVED | REJECTED
  warden_status: PENDING | APPROVED | REJECTED
  
  created_at: DateTime
  qr_image: File (generated when warden approves)
}
```

When **warden_status = APPROVED**, the system:
1. ✓ Generates QR code
2. ✓ Sends SMS notification to student
3. ✓ Sends SMS notification to parents
4. ✓ Makes receipt available for download
