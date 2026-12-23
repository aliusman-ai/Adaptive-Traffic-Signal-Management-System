# Adaptive Traffic Signal Management System - round-based MARS 4.5 edition
# Step 7 input, one service per eligible road, arrivals only at round end.
.data
northName: .asciiz "North"
southName: .asciiz "South"
eastName:  .asciiz "East"
westName:  .asciiz "West"

.align 2
roadNames:     .word northName, southName, eastName, westName
vehicleCount:  .space 16             # Four integer values, loaded from file
waitingTime:   .space 16
emergencyFlag: .space 16
priorityScore: .space 16             # Four integer priority scores
arrivalData:   .space 80             # Five cycles x four roads, 4 bytes each
arrivalEmergencyData: .space 80        # Per-cycle per-road emergency (0 or 1)
totalNewEmergencies: .word 0          # Count of new emergency flags across cycles
cycleCount:    .word 0
totalServed:   .word 0
totalArrivals: .word 0
totalGreen:    .word 0


servedThisCycle: .space 16
selectionClass: .space 16
roundGreen: .word 0
roundServed: .word 0
roundArrivals: .word 0
roundEmergencies: .word 0
reportWritePtr: .word 0
# At most 20 phases (< 600 bytes each), five rounds and summary (< 4 KiB).
reportBuffer: .space 32768
numberScratch: .space 16
inputBuffer: .space 1024
parsePtr: .word 0
parseEnd: .word 0

inputFile: .asciiz "traffic.txt"
outputFile: .asciiz "round_report.txt"
fileError: .asciiz "ERROR: Invalid or missing traffic.txt\n"
reportFailMsg: .asciiz "ERROR: Could not write round_report.txt\n"
titleText: .asciiz "ROUND SIGNAL REPORT\nRoad order: North South East West\nClasses: 0 ineligible, 1 normal, 2 protected, 3 emergency\nINITIAL\n"
cycleText: .asciiz "\nCYCLE "
phaseText: .asciiz "PHASE "
reasonText: .asciiz "Reason: "
normalText: .asciiz "Highest normal priority score\n"
protectedText: .asciiz "Waiting-time protection (120+ seconds)\n"
emergencyText: .asciiz "Emergency vehicle priority\n"
beforeText: .asciiz "Before service\n"
afterText: .asciiz "After service\n"
scoresText: .asciiz "Scores:"
classText: .asciiz "Classes:"
greenText: .asciiz "Green seconds: "
servedText: .asciiz "Served: "
queueText: .asciiz "Queues:"
waitText: .asciiz "Waiting seconds:"
flagsText: .asciiz "Pending:"
endText: .asciiz "END OF CYCLE "
arrivalText: .asciiz "New vehicles:"
newFlagsText: .asciiz "New emergencies:"
arrivalSum: .asciiz "Arrivals: "
newSum: .asciiz "Emergency requests: "
summaryText: .asciiz "\nFINAL SUMMARY\nCycles: "
newline: .asciiz "\n"
spaceText: .asciiz " "

.macro emit (%label)
    la $a0, %label
    jal appendString
.end_macro
.macro numberLine (%label, %reg)
    emit (%label)
    move $a0, %reg
    jal appendNumber
    emit (newline)
.end_macro
.macro field (%label, %word)
    emit (%label)
    lw $a0, %word
    jal appendNumber
    emit (newline)
.end_macro
.macro vector (%label, %array)
    emit (%label)
    la $a0, %array
    jal appendVector
.end_macro
.macro snapshot
    vector (queueText, vehicleCount)
    vector (waitText, waitingTime)
    vector (flagsText, emergencyFlag)
.end_macro

.text
.globl main
main:
    jal readTrafficFile
    bnez $v0, mainFileError
    la $t0, reportBuffer
    sw $t0, reportWritePtr
    emit (titleText)
    snapshot
    li $s4, 0                     # round index
    lw $s5, cycleCount
cycleMainLoop:
    beq $s4, $s5, allCyclesDone
    addiu $s6, $s4, 1
    numberLine (cycleText, $s6)
    sw $zero, roundGreen
    sw $zero, roundServed
    la $t0, servedThisCycle
    sw $zero, 0($t0)
    sw $zero, 4($t0)
    sw $zero, 8($t0)
    sw $zero, 12($t0)
    li $s7, 0                     # phases completed
phaseLoop:
    jal calculateAllPriorities
    jal selectPriorityRoad
    bltz $v0, roundEnd
    move $s0, $v0
    move $s1, $v1
    addiu $s7, $s7, 1
    emit (phaseText)
    move $a0, $s7
    jal appendNumber
    emit (spaceText)
    sll $t0, $s0, 2
    lw $a0, roadNames($t0)
    jal appendString
    emit (newline)
    emit (reasonText)
    la $a0, normalText
    beq $s1, 1, reasonReady
    la $a0, protectedText
    beq $s1, 2, reasonReady
    la $a0, emergencyText
reasonReady:
    jal appendString
    vector (scoresText, priorityScore)
    vector (classText, selectionClass)
    emit (beforeText)
    snapshot

    sll $t0, $s0, 2
    lw $s6, vehicleCount($t0)
    move $a0, $s6
    jal calculateGreenTime
    move $s2, $v0
    move $a0, $s6
    move $a1, $s2
    jal estimateVehiclesServed
    move $s3, $v0
    numberLine (greenText, $s2)
    numberLine (servedText, $s3)
    move $a0, $s0
    move $a1, $s3
    move $a2, $s2
    li $a3, -1                    # service only
    jal updateTrafficData
    sll $t0, $s0, 2
    li $t1, 1
    sw $t1, servedThisCycle($t0)
    lw $t0, roundServed
    addu $t0, $t0, $s3
    sw $t0, roundServed
    lw $t0, roundGreen
    addu $t0, $t0, $s2
    sw $t0, roundGreen
    emit (afterText)
    snapshot
    j phaseLoop

roundEnd:
    # No remaining eligible roads. This path also handles zero-phase rounds.
    li $a0, -1
    move $a1, $zero
    move $a2, $zero
    move $a3, $s4
    jal updateTrafficData
    sw $v0, roundArrivals
    lw $t0, totalArrivals
    addu $t0, $t0, $v0
    sw $t0, totalArrivals
    lw $t0, totalGreen
    lw $t1, roundGreen
    addu $t0, $t0, $t1
    sw $t0, totalGreen
    lw $t0, totalServed
    lw $t1, roundServed
    addu $t0, $t0, $t1
    sw $t0, totalServed

    addiu $s6, $s4, 1
    numberLine (endText, $s6)
    sll $s6, $s4, 4
    emit (arrivalText)
    la $a0, arrivalData
    addu $a0, $a0, $s6
    jal appendVector
    emit (newFlagsText)
    la $a0, arrivalEmergencyData
    addu $a0, $a0, $s6
    jal appendVector
    field (greenText, roundGreen)
    field (servedText, roundServed)
    field (arrivalSum, roundArrivals)
    field (newSum, roundEmergencies)
    snapshot
    addiu $s4, $s4, 1
    j cycleMainLoop

allCyclesDone:
    emit (summaryText)
    move $a0, $s5
    jal appendNumber
    emit (newline)
    field (greenText, totalGreen)
    field (servedText, totalServed)
    field (arrivalSum, totalArrivals)
    field (newSum, totalNewEmergencies)
    snapshot
    lw $t0, reportWritePtr
    sb $zero, 0($t0)
    li $v0, 4
    la $a0, reportBuffer
    syscall
    j reportWriteFile

mainReportError:
    li $v0, 4
    la $a0, reportFailMsg
    syscall
    li $v0, 10
    syscall

mainFileError:
    li $v0, 4
    la $a0, fileError
    syscall
    li $v0, 10
    syscall

# readTrafficFile:
# Opens a file, reads its contents into inputBuffer, then parses
# 4 initial road records (vehicles, waiting, emergency), 1 cycle count,
# then, for EACH cycle, 4 vehicle arrivals followed by 4 emergency flags.
# Each flag 1 requires at least one newly arriving vehicle on that road.
# Returns $v0 = 0 on success or -1 on failure.
# Saves $ra and the $s registers it modifies (MIPS calling convention).
readTrafficFile:
    addiu $sp, $sp, -24
    sw $s0, 0($sp)
    sw $s1, 4($sp)
    sw $s2, 8($sp)
    sw $s3, 12($sp)
    sw $s4, 16($sp)
    sw $ra, 20($sp)

    # Syscall 13: open file for reading
    li $v0, 13
    la $a0, inputFile
    li $a1, 0                     # read only
    li $a2, 0
    syscall
    bltz $v0, loadFailed
    move $s0, $v0                 # file descriptor

    # Syscall 14: read up to 1024 bytes
    li $v0, 14
    move $a0, $s0
    la $a1, inputBuffer
    li $a2, 1024
    syscall
    move $s1, $v0                 # number of bytes read, or negative

    # Syscall 16: always close the opened file
    li $v0, 16
    move $a0, $s0
    syscall

    blez $s1, loadFailed

    # Initialize parser pointers [start, end)
    la $t0, inputBuffer
    sw $t0, parsePtr
    addu $t1, $t0, $s1
    sw $t1, parseEnd

    li $s2, 0                     # road index
loadRoadLoop:
    # Parse vehicle count
    jal parseNextInt
    bnez $v1, loadFailed
    li $t0, 10001
    sltu $t1, $v0, $t0            # values 0..10000
    beqz $t1, loadFailed
    sll $t0, $s2, 2
    la $t1, vehicleCount
    addu $t1, $t1, $t0
    sw $v0, 0($t1)

    # Parse waiting time (seconds)
    jal parseNextInt
    bnez $v1, loadFailed
    li $t0, 100001
    sltu $t1, $v0, $t0            # values 0..100000
    beqz $t1, loadFailed
    sll $t0, $s2, 2
    la $t1, waitingTime
    addu $t1, $t1, $t0
    sw $v0, 0($t1)

    # Parse emergency flag (must be 0 or 1)
    jal parseNextInt
    bnez $v1, loadFailed
    sltiu $t0, $v0, 2
    beqz $t0, loadFailed
    sll $t0, $s2, 2
    la $t1, emergencyFlag
    addu $t1, $t1, $t0
    sw $v0, 0($t1)
    # Initial emergency requires at least one vehicle in its queue.
    beqz $v0, initialFlagOK
    la $t1, vehicleCount
    addu $t1, $t1, $t0
    lw $t2, 0($t1)
    beqz $t2, loadFailed
initialFlagOK:
    addiu $s2, $s2, 1
    li $t0, 4
    bne $s2, $t0, loadRoadLoop

    # Read simulation cycle count: allowed values 1..5.
    jal parseNextInt
    bnez $v1, loadFailed
    beqz $v0, loadFailed
    sltiu $t0, $v0, 6
    beqz $t0, loadFailed
    sw $v0, cycleCount
    move $s3, $v0               # number of cycles

    # Read two 4-integer rows PER cycle:
    # (1) North South East West arriving vehicle counts
    # (2) North South East West emergency flags (0/1)
    li $s2, 0                  # cycle index 0..cycleCount-1
readCycleLoop:
    beq $s2, $s3, allInputLoaded
    li $s4, 0                  # road index 0..3
readCycleArrivalCounts:
    li $t0, 4
    beq $s4, $t0, readCycleEmergencySetup
    jal parseNextInt
    bnez $v1, loadFailed
    sltiu $t0, $v0, 201         # 0..200 arrivals per road per cycle
    beqz $t0, loadFailed
    sll $t0, $s2, 2            # index = cycle*4 + road
    addu $t0, $t0, $s4
    sll $t0, $t0, 2            # byte offset
    la $t1, arrivalData
    addu $t1, $t1, $t0
    sw $v0, 0($t1)
    addiu $s4, $s4, 1
    j readCycleArrivalCounts

readCycleEmergencySetup:
    li $s4, 0
readCycleEmergencyFlags:
    li $t0, 4
    beq $s4, $t0, readNextCycle
    jal parseNextInt
    bnez $v1, loadFailed
    sltiu $t0, $v0, 2           # 0=none; 1=at least one emergency
    beqz $t0, loadFailed
    sll $t0, $s2, 2
    addu $t0, $t0, $s4
    sll $t0, $t0, 2
    la $t1, arrivalEmergencyData
    addu $t1, $t1, $t0
    sw $v0, 0($t1)
    beqz $v0, readFlagValid
    # The flag cannot be set if zero vehicles arrive on that road.
    la $t1, arrivalData
    addu $t1, $t1, $t0
    lw $t2, 0($t1)
    beqz $t2, loadFailed
readFlagValid:
    addiu $s4, $s4, 1
    j readCycleEmergencyFlags
readNextCycle:
    addiu $s2, $s2, 1
    j readCycleLoop

allInputLoaded:
    move $v0, $zero
    j loadDone

loadFailed:
    li $v0, -1
loadDone:
    lw $s0, 0($sp)
    lw $s1, 4($sp)
    lw $s2, 8($sp)
    lw $s3, 12($sp)
    lw $s4, 16($sp)
    lw $ra, 20($sp)
    addiu $sp, $sp, 24
    jr $ra

# parseNextInt:
# Read the next unsigned decimal integer within [parsePtr, parseEnd).
# Skips spaces, tabs, CR and LF (Windows line endings are supported).
# Returns $v0 = integer and $v1 = 0 on success; $v1 = 1 on failure.
# Clobbers only temporary registers, so it needs no stack frame.
parseNextInt:
    lw $t0, parsePtr
    lw $t1, parseEnd

skipWhitespace:
    beq $t0, $t1, parseFailed
    lbu $t2, 0($t0)
    li $t3, 32
    beq $t2, $t3, skipOne
    li $t3, 10
    beq $t2, $t3, skipOne
    li $t3, 13
    beq $t2, $t3, skipOne
    li $t3, 9
    beq $t2, $t3, skipOne
    j parseDigitsStart

skipOne:
    addiu $t0, $t0, 1
    j skipWhitespace

parseDigitsStart:
    move $v0, $zero              # number being built
    move $t4, $zero              # saw at least one digit?

parseDigits:
    beq $t0, $t1, parseDigitsDone
    lbu $t2, 0($t0)
    li $t3, 48                   # '0'
    blt $t2, $t3, parseDigitsDone
    li $t3, 57                   # '9'
    bgt $t2, $t3, parseDigitsDone
    addiu $t2, $t2, -48
    li $t5, 10
    mul $v0, $v0, $t5
    addu $v0, $v0, $t2
    li $t4, 1
    addiu $t0, $t0, 1
    j parseDigits

parseDigitsDone:
    beqz $t4, parseFailed
    sw $t0, parsePtr             # next call resumes here
    move $v1, $zero
    jr $ra

parseFailed:
    move $v0, $zero
    li $v1, 1
    jr $ra


# STEP 3: PRIORITY ALGORITHM
# ---------------------------------------------------------------------
# calculatePriority($a0=vehicles, $a1=waitingSeconds) -> $v0=score
# Score = 2*vehicles + floor(waitingSeconds / 10)
# Values are nonnegative and validated by the file loader.
calculatePriority:
    sll  $t0, $a0, 1
    li   $t1, 10
    div  $a1, $t1
    mflo $t2
    addu $v0, $t0, $t2
    jr   $ra

# calculateAllPriorities() -> priorityScore[0..3]
# $s0 holds the road index across calls; caller-saved temporaries
# cannot be trusted to survive a called procedure.
calculateAllPriorities:
    addiu $sp, $sp, -8
    sw    $s0, 0($sp)
    sw    $ra, 4($sp)
    li    $s0, 0
allPriorityLoop:
    li    $t0, 4
    beq   $s0, $t0, allPriorityDone
    sll   $t0, $s0, 2
    la    $t1, vehicleCount
    addu  $t1, $t1, $t0
    lw    $a0, 0($t1)
    la    $t1, waitingTime
    addu  $t1, $t1, $t0
    lw    $a1, 0($t1)
    jal   calculatePriority
    sll   $t0, $s0, 2
    la    $t1, priorityScore
    addu  $t1, $t1, $t0
    sw    $v0, 0($t1)
    addiu $s0, $s0, 1
    j     allPriorityLoop
allPriorityDone:
    lw    $s0, 0($sp)
    lw    $ra, 4($sp)
    addiu $sp, $sp, 8
    jr    $ra

# selectPriorityRoad() -> $v0: index (0..3), -1 if none eligible
#                         $v1: selection class, 0 if none
# Class 3: emergency on a nonempty road
# Class 2: waiting >= 120 seconds on a nonempty road
# Class 1: ordinary nonempty road
# Highest class wins, then score, then waiting time, then vehicle count.
# If all are tied, the earlier road (North, South, East, West) wins.
selectPriorityRoad:
    addiu $sp, $sp, -24
    sw $s0, 0($sp)
    sw $s1, 4($sp)
    sw $s2, 8($sp)
    sw $s3, 12($sp)
    sw $s4, 16($sp)
    sw $s5, 20($sp)

    li $s0, -1               # best index
    li $s1, 0                # best class
    li $s2, -1               # best score
    li $s3, -1               # best wait
    li $s4, -1               # best vehicles
    li $s5, 0                # current index
selectionLoop:
    li  $t0, 4
    beq $s5, $t0, selectionDone
    sll $t0, $s5, 2
    sw $zero, selectionClass($t0)
    lw $t1, servedThisCycle($t0)
    bnez $t1, selectionNext

    la   $t1, vehicleCount
    addu $t1, $t1, $t0
    lw   $t2, 0($t1)          # current vehicles
    beqz $t2, selectionNext  # don't give empty roads a green

    la   $t1, waitingTime
    addu $t1, $t1, $t0
    lw   $t3, 0($t1)          # current waiting seconds

    la   $t1, priorityScore
    addu $t1, $t1, $t0
    lw   $t4, 0($t1)          # current normal score

    la   $t1, emergencyFlag
    addu $t1, $t1, $t0
    lw   $t5, 0($t1)

    li   $t6, 1              # ordinary priority
    beqz $t5, checkMaxWait
    li   $t6, 3              # emergency priority
    j    compareCandidate
checkMaxWait:
    li   $t7, 120
    blt  $t3, $t7, compareCandidate
    li   $t6, 2              # waiting-time protection

compareCandidate:
    sw $t6, selectionClass($t0)
    bgt  $t6, $s1, candidateBetter
    blt  $t6, $s1, selectionNext
    bgt  $t4, $s2, candidateBetter
    blt  $t4, $s2, selectionNext
    bgt  $t3, $s3, candidateBetter
    blt  $t3, $s3, selectionNext
    bgt  $t2, $s4, candidateBetter
    j    selectionNext

candidateBetter:
    move $s0, $s5
    move $s1, $t6
    move $s2, $t4
    move $s3, $t3
    move $s4, $t2
selectionNext:
    addiu $s5, $s5, 1
    j selectionLoop

selectionDone:
    move $v0, $s0
    move $v1, $s1
    lw $s0, 0($sp)
    lw $s1, 4($sp)
    lw $s2, 8($sp)
    lw $s3, 12($sp)
    lw $s4, 16($sp)
    lw $s5, 20($sp)
    addiu $sp, $sp, 24
    jr $ra


# calculateGreenTime($a0=number of vehicles) -> $v0=seconds
# Formula: clamp(10 + floor(vehicles/2), 10, 40).
# Called only for a selected, nonempty road.
calculateGreenTime:
    srl   $t0, $a0, 1
    addiu $v0, $t0, 10
    li    $t1, 40
    ble   $v0, $t1, greenTimeDone
    move  $v0, $t1
greenTimeDone:
    jr    $ra

# estimateVehiclesServed($a0=queue, $a1=greenSeconds) -> $v0=count
# Educational assumption: 1 vehicle passes per 2 seconds.
# The count cannot exceed the queue size.
estimateVehiclesServed:
    srl $t0, $a1, 1
    slt $t1, $a0, $t0
    bnez $t1, servedUseQueue
    move $v0, $t0
    jr $ra
servedUseQueue:
    move $v0, $a0
    jr $ra


# updateTrafficData(selected, served, green, cycleIndex)
# Negative cycleIndex: service only. Otherwise apply arrivals with no green.
updateTrafficData:
    addiu $sp, $sp, -28
    sw $s0, 0($sp)
    sw $s1, 4($sp)
    sw $s2, 8($sp)
    sw $s3, 12($sp)
    sw $s4, 16($sp)
    sw $s5, 20($sp)
    sw $s6, 24($sp)

    move $s0, $a0             # selected index
    move $s1, $a1             # vehicles served
    move $s2, $a2             # green duration
    move $s3, $a3             # cycle index
    move $s4, $zero          # road index
    move $s5, $zero          # arrivals accumulated
    move $s6, $zero          # emergency requests newly arriving

updateRoadLoop:
    li $t0, 4
    beq $s4, $t0, updateRoadDone
    sll $t0, $s4, 2

    la $t1, vehicleCount
    addu $t1, $t1, $t0
    lw $t2, 0($t1)            # queue before service/arrivals

    la $t3, waitingTime
    addu $t3, $t3, $t0
    lw $t4, 0($t3)            # waiting counter

    bne $s4, $s0, updateNotSelected
    subu $t2, $t2, $s1       # selected road serves vehicles
    move $t4, $zero          # selected road just received green
    la $t5, emergencyFlag
    addu $t5, $t5, $t0
    sw $zero, 0($t5)         # assumed emergency vehicle has passed
    j updateAfterService

updateNotSelected:
    beqz $t2, updateEmpty
    addu $t4, $t4, $s2       # waiting while another road receives green
    j updateAfterService
updateEmpty:
    move $t4, $zero

updateAfterService:
    sw $t2, 0($t1)
    sw $t4, 0($t3)
    bltz $s3, updateEmergencyDone
    # Add arrivals from arrivalData[cycleIndex*4 + roadIndex].
    sll  $t5, $s3, 2
    addu $t5, $t5, $s4
    sll  $t5, $t5, 2
    la   $t6, arrivalData
    addu $t6, $t6, $t5
    lw   $t7, 0($t6)
    addu $s5, $s5, $t7

    # Newly-arriving vehicles start with no waiting counter if queue
    # became empty just before their arrival.
    bnez $t2, updateAddArrivals
    move $t4, $zero
updateAddArrivals:
    addu $t2, $t2, $t7
    sw $t2, 0($t1)
    sw $t4, 0($t3)

    # Set an emergency request from this cycle's NEW arrivals.
    # Arrivals occur after the current green; a newly arrived emergency
    # is considered at the START OF THE NEXT cycle. If a selected road
    # has a new emergency, the flag MUST remain set for next cycle.
    la   $t8, arrivalEmergencyData
    addu $t8, $t8, $t5
    lw   $t9, 0($t8)
    beqz $t9, updateEmergencyDone
    la   $t8, emergencyFlag
    addu $t8, $t8, $t0
    sw   $t9, 0($t8)          # flag=1: new emergency now pending
    addu $s6, $s6, $t9
updateEmergencyDone:
    addiu $s4, $s4, 1
    j updateRoadLoop

updateRoadDone:
    sw $s6, roundEmergencies
    lw   $t0, totalNewEmergencies
    addu $t0, $t0, $s6
    sw   $t0, totalNewEmergencies
    move $v0, $s5
    lw $s0, 0($sp)
    lw $s1, 4($sp)
    lw $s2, 8($sp)
    lw $s3, 12($sp)
    lw $s4, 16($sp)
    lw $s5, 20($sp)
    lw $s6, 24($sp)
    addiu $sp, $sp, 28
    jr $ra


# Append four space-separated values in Step 7 order.
appendVector:
    addiu $sp, $sp, -12
    sw $ra, 8($sp)
    sw $s0, 4($sp)
    sw $s1, 0($sp)
    move $s0, $a0
    addiu $s1, $s0, 16
vectorLoop:
    emit (spaceText)
    lw $a0, 0($s0)
    jal appendNumber
    addiu $s0, $s0, 4
    bne $s0, $s1, vectorLoop
    emit (newline)
    lw $s1, 0($sp)
    lw $s0, 4($sp)
    lw $ra, 8($sp)
    addiu $sp, $sp, 12
    jr $ra

reportWriteFile:
    # Open for write (flag 1 creates/truncates in MARS).
    li $v0, 13
    la $a0, outputFile
    li $a1, 1
    move $a2, $zero
    syscall
    bltz $v0, mainReportError
    move $s2, $v0                  # file descriptor

    la $t0, reportBuffer
    lw $t1, reportWritePtr
    subu $s3, $t1, $t0             # number of bytes to write
    li $v0, 15
    move $a0, $s2
    move $a1, $t0
    move $a2, $s3
    syscall
    move $s0, $v0                  # write result (bytes or error)

    li $v0, 16                    # close even if write failed
    move $a0, $s2
    syscall
    bne $s0, $s3, mainReportError

    li $v0, 10
    syscall

# appendString($a0=address of null-terminated ASCII string)
# Adds characters to reportBuffer, updates reportWritePtr.
# Calls no other procedure and uses only temporary registers.
appendString:
    lw $t0, reportWritePtr
    move $t1, $a0
appendStringLoop:
    lbu $t2, 0($t1)
    beqz $t2, appendStringDone
    sb $t2, 0($t0)
    addiu $t0, $t0, 1
    addiu $t1, $t1, 1
    j appendStringLoop
appendStringDone:
    sw $t0, reportWritePtr
    jr $ra

# appendNumber($a0=nonnegative integer)
# Converts the integer to decimal ASCII and appends to reportBuffer.
# Uses numberScratch for reversed digits; has no nested calls.
appendNumber:
    lw $t0, reportWritePtr
    move $t1, $a0
    la $t2, numberScratch
    li $t3, 0
    bnez $t1, appendNumberDigitLoop
    li $t4, 48
    sb $t4, 0($t0)
    addiu $t0, $t0, 1
    sw $t0, reportWritePtr
    jr $ra
appendNumberDigitLoop:
    li $t4, 10
    divu $t1, $t4
    mflo $t1
    mfhi $t5
    addiu $t5, $t5, 48
    sb $t5, 0($t2)
    addiu $t2, $t2, 1
    addiu $t3, $t3, 1
    bnez $t1, appendNumberDigitLoop
appendNumberReverseLoop:
    addiu $t2, $t2, -1
    lbu $t5, 0($t2)
    sb $t5, 0($t0)
    addiu $t0, $t0, 1
    addiu $t3, $t3, -1
    bnez $t3, appendNumberReverseLoop
    sw $t0, reportWritePtr
    jr $ra
