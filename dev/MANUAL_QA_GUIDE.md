# Manual QA Guide - TN License Plate Renewal Reminder

This guide walks through manual testing of the integration in a Home Assistant development instance.

## Prerequisites

- Home Assistant Core or Home Assistant OS running (2023.8+)
- SSH access to Home Assistant (for file copying)
- Test license plates with known expiration months
- Mobile app or notification service configured (for blueprint testing)

## Installation & Setup

### 1. Copy Integration to Home Assistant

```bash
# From development machine
cd /home/rooster/Repo/tncountyrenewalreminder

# Copy to Home Assistant config folder (adjust path/user as needed)
scp -r custom_components/tn_plate_renewal/ homeassistant@homeassistant.local:/config/custom_components/

# Verify files copied
ssh homeassistant@homeassistant.local "ls -la /config/custom_components/tn_plate_renewal/"
```

### 2. Restart Home Assistant

**Via UI**: Settings → System → Restart

**Via SSH**:
```bash
ha core restart
```

### 3. Enable Debug Logging (Optional but Recommended)

Edit `/config/configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.tn_plate_renewal: debug
```

Save and restart Home Assistant.

## Test Plan

### ✅ Test 1: Integration Discovery & Initial Setup

**Steps**:
1. Go to **Settings** → **Devices & Services**
2. Click **+ Add Integration** (bottom right)
3. Search for "TN License Plate Renewal Reminder" or "renewal"
4. Click on the integration

**Expected Results**:
- Integration appears in search results
- Installation flow starts
- Prompted for integration name (default: "TN License Plate Renewal Reminder")

**Acceptance**:
- [ ] Integration found in search
- [ ] Setup form displays with name field
- [ ] Default name pre-filled

---

### ✅ Test 2: Complete Initial Setup

**Steps**:
1. Keep default name or enter custom name
2. Click **Submit**

**Expected Results**:
- Integration added successfully
- Appears in the integrations list
- Shows status: "Configured" or similar

**Acceptance**:
- [ ] Integration appears on Devices & Services page
- [ ] No error messages
- [ ] Configure button available

---

### ✅ Test 3: Configure Global Options

**Steps**:
1. Click **Configure** on the TN License Plate Renewal Reminder integration
2. Note current values
3. Modify settings:
   - Rate Delay: 2 minutes
   - Retry Days: 10
   - Precheck Months: 2
   - Monthly Check Day: 15
4. Click **Submit**

**Expected Results**:
- Options form displays with current values
- All fields editable
- Changes saved successfully

**Acceptance**:
- [ ] Options form loads
- [ ] Current values displayed correctly
- [ ] Can modify all four settings
- [ ] Submit succeeds without error
- [ ] Reopening shows updated values

---

### ✅ Test 4: Add First Plate (Valid Input)

**Steps**:
1. Click **Configure** → **Manage Plates**
2. Select action: **add**
3. Fill in:
   - Plate: `ABC1234`
   - Name: `Test Vehicle 1`
   - Expiration Month: `6` (June)
4. Click **Submit**

**Expected Results**:
- Add plate form displays
- Plate is uppercased automatically
- Plate added successfully
- Sensor entity created: `sensor.tn_renewal_abc1234`

**Acceptance**:
- [ ] Add form loads
- [ ] All fields accept input
- [ ] Submit succeeds
- [ ] No error messages

---

### ✅ Test 5: Verify Sensor Entity Created

**Steps**:
1. Go to **Developer Tools** → **States**
2. Search for `sensor.tn_renewal_abc1234`
3. Click on the entity to view details

**Expected Results**:
- Entity exists
- Attributes show:
  - `plate: ABC1234`
  - `name: Test Vehicle 1`
  - `expires_month: 6`
  - Other attributes as defined

**Acceptance**:
- [ ] Entity found in states list
- [ ] Plate attribute matches (uppercased)
- [ ] Name attribute correct
- [ ] Expiration month correct
- [ ] State shows initial value (e.g., "Pending" or "Unknown")

---

### ✅ Test 6: Add Second Plate

**Steps**:
1. **Configure** → **Manage Plates** → **add**
2. Fill in:
   - Plate: `xyz9876` (test lowercase)
   - Name: `Test Vehicle 2`
   - Expiration Month: `12` (December)
3. Submit

**Expected Results**:
- Second plate added
- Plate uppercased to `XYZ9876`
- New sensor: `sensor.tn_renewal_xyz9876`

**Acceptance**:
- [ ] Second plate saved
- [ ] Lowercase converted to uppercase
- [ ] Second sensor entity exists
- [ ] Both sensors visible in States

---

### ✅ Test 7: Input Validation - Invalid Expiration Month

**Steps**:
1. **Configure** → **Manage Plates** → **add**
2. Fill in:
   - Plate: `TEST123`
   - Name: `Invalid Month Test`
   - Expiration Month: `13` (invalid)
3. Try to submit

**Expected Results**:
- Form validation error
- Cannot submit
- Error message indicates valid range (1-12)

**Acceptance**:
- [ ] Validation prevents submission
- [ ] Clear error message displayed
- [ ] Form stays open for correction

---

### ✅ Test 8: Input Validation - Missing Required Field

**Steps**:
1. **Configure** → **Manage Plates** → **add**
2. Fill in only:
   - Plate: `PARTIAL`
   - (Leave Name and Expiration Month empty)
3. Try to submit

**Expected Results**:
- Form validation error
- Cannot submit until all required fields filled

**Acceptance**:
- [ ] Validation prevents submission
- [ ] Required fields indicated
- [ ] Form retains entered data

---

### ✅ Test 9: Edit Existing Plate

**Steps**:
1. **Configure** → **Manage Plates**
2. Action: **edit**
3. Index: `0` (first plate)
4. Modify name to `Updated Vehicle 1`
5. Change expiration month to `8`
6. Submit

**Expected Results**:
- Edit form pre-populated with current values
- Changes saved
- Sensor entity updated (same entity ID, new attributes)

**Acceptance**:
- [ ] Edit form shows current plate data
- [ ] Can modify all fields
- [ ] Submit succeeds
- [ ] Sensor attributes updated
- [ ] Entity ID unchanged

---

### ✅ Test 10: Remove Plate

**Steps**:
1. **Configure** → **Manage Plates**
2. Action: **remove**
3. Index: `1` (second plate - XYZ9876)
4. Submit

**Expected Results**:
- Plate removed from configuration
- Sensor entity `sensor.tn_renewal_xyz9876` removed
- Only first plate sensor remains

**Acceptance**:
- [ ] Remove succeeds
- [ ] Sensor entity gone from States
- [ ] Other plates unaffected
- [ ] No errors in logs

---

### ✅ Test 11: Coordinator Update (Force Refresh)

**Steps**:
1. Go to **Developer Tools** → **Services**
2. Call service: `homeassistant.update_entity`
3. Target: `sensor.tn_renewal_abc1234`
4. Click **Call Service**
5. Check logs: **Settings** → **System** → **Logs**

**Expected Results**:
- Coordinator runs update
- HTTP POST to TN County Clerk site
- Sensor state updated
- Debug logs show:
  - "Checking plate ABC1234"
  - Rate delay applied (if multiple plates)
  - Parse results or errors

**Acceptance**:
- [ ] Service call succeeds
- [ ] Logs show update triggered
- [ ] HTTP request logged
- [ ] No Python exceptions
- [ ] Sensor state/attributes updated

---

### ✅ Test 12: Check Conditional Logic (Within Precheck Window)

**Steps**:
1. Ensure one plate has `expires_month` within 2 months of current month
   - Example: If today is October, use expires_month = 11 or 12
2. Force coordinator refresh
3. Check logs

**Expected Results**:
- Plate within precheck window is checked
- HTTP POST made for this plate
- Logs confirm: "Plate ABC1234 is within precheck window"

**Acceptance**:
- [ ] Plate checked (logs confirm)
- [ ] HTTP request made
- [ ] Sensor updated

---

### ✅ Test 13: Check Conditional Logic (Outside Precheck Window)

**Steps**:
1. Ensure one plate has `expires_month` > precheck_months away
   - Example: If precheck=2 and today is October, use expires_month = 4 (April)
2. Force coordinator refresh
3. Check logs

**Expected Results**:
- Plate outside precheck window skipped
- No HTTP POST for this plate
- Logs confirm: "Plate ABC1234 skipped (not in precheck window)"

**Acceptance**:
- [ ] Plate skipped (logs confirm)
- [ ] No HTTP request for this plate
- [ ] Sensor retains previous state

---

### ✅ Test 14: Rate Limiting Between Plates

**Steps**:
1. Add 3 plates with expiration months within precheck window
2. Set Rate Delay to 1 minute (via Configure)
3. Force coordinator refresh
4. Watch timestamps in logs

**Expected Results**:
- Plates checked sequentially
- 1-minute delay between each POST
- Logs show: "Waiting 60 seconds before next plate"

**Acceptance**:
- [ ] Sequential checks observed
- [ ] Rate delay applied between requests
- [ ] Timestamps confirm ~1 min spacing

---

### ✅ Test 15: Automation Blueprint - Upcoming Renewal

**Steps**:
1. Go to **Settings** → **Automations & Scenes**
2. Click **+ Create Automation** → **Use a blueprint**
3. Search for "TN Renewal - Upcoming"
4. Configure:
   - Plate sensor: `sensor.tn_renewal_abc1234`
   - Days before: 30
   - Notification service: (your mobile app)
5. Save automation

**Expected Results**:
- Blueprint imported and available
- Configuration form displays
- Automation created successfully

**Acceptance**:
- [ ] Blueprint found
- [ ] Form accepts inputs
- [ ] Automation saved
- [ ] Shows in automations list

---

### ✅ Test 16: Automation Blueprint - Late Renewal

**Steps**:
1. Create automation from "TN Renewal - Late" blueprint
2. Configure:
   - Plate sensor: `sensor.tn_renewal_abc1234`
   - Notification service: (your mobile app)
3. Save

**Expected Results**:
- Blueprint works same as Test 15
- Late renewal automation created

**Acceptance**:
- [ ] Blueprint imported
- [ ] Automation created
- [ ] No errors

---

### ✅ Test 17: Test Automation Trigger (Manual)

**Steps**:
1. Go to created automation
2. Click **⋮** menu → **Run**
3. Check for notification

**Expected Results**:
- Automation executes
- Notification sent (if conditions met)
- OR skipped (if conditions not met)

**Acceptance**:
- [ ] Can trigger manually
- [ ] Automation runs
- [ ] Logs show execution
- [ ] No errors

---

### ✅ Test 18: Reload Integration

**Steps**:
1. Go to **Devices & Services**
2. Click **⋮** on TN License Plate Renewal Reminder
3. Select **Reload**

**Expected Results**:
- Integration reloads
- Sensors remain
- Configuration preserved
- No errors

**Acceptance**:
- [ ] Reload succeeds
- [ ] Sensors still present
- [ ] Attributes unchanged
- [ ] No Python exceptions in logs

---

### ✅ Test 19: Remove Integration

**Steps**:
1. **Devices & Services**
2. Click **⋮** on TN License Plate Renewal Reminder
3. Select **Delete**
4. Confirm deletion

**Expected Results**:
- Integration removed
- All sensor entities deleted
- Configuration cleared
- No orphaned entities

**Acceptance**:
- [ ] Integration deleted
- [ ] Sensors removed from States
- [ ] No integration listed anymore
- [ ] Clean removal (no errors)

---

### ✅ Test 20: Re-add Integration (Verify Clean State)

**Steps**:
1. Add integration again (Test 1-2)
2. Verify starts fresh (no old plates)
3. Add plates again

**Expected Results**:
- Fresh installation
- No leftover configuration
- Can reconfigure from scratch

**Acceptance**:
- [ ] Integration adds cleanly
- [ ] No old plates present
- [ ] Options reset to defaults
- [ ] Can configure as new

---

## Post-QA Checklist

After completing all tests:

- [ ] All critical tests passed (1-10, 15-20)
- [ ] No Python exceptions in logs
- [ ] No Home Assistant warnings about integration
- [ ] Sensors update correctly
- [ ] Configuration options work as expected
- [ ] Automations can be created from blueprints
- [ ] Integration can be reloaded and removed cleanly

## Known Issues / Edge Cases to Document

**Record any issues found during testing**:

1. Issue: ___________________________________________
   - Steps to reproduce: _____________________________
   - Expected: _______________________________________
   - Actual: _________________________________________
   - Severity: [ ] Critical [ ] Major [ ] Minor [ ] Cosmetic

2. Issue: ___________________________________________
   ...

## Test Environment Info

- Home Assistant Version: ______________
- Installation Type: [ ] Core [ ] OS [ ] Supervised [ ] Container
- Python Version (if Core): ______________
- Test Date: ______________
- Tester: ______________

## Notes

_Add any additional observations, performance notes, or feedback here._

---

**Next Steps After QA**:
1. Address any critical/major issues found
2. Update documentation based on findings
3. Consider adding integration tests for Home Assistant runtime
4. Submit for HACS review (if applicable)
