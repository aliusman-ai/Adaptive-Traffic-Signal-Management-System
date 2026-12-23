# Adaptive Traffic Signal Management System
# STEP 7: Dynamic emergency arrivals; extends tested Step 6
# Simulator: MARS 4.5 (MIPS32)

.data
heading:        .asciiz "\n=== ADAPTIVE TRAFFIC SIGNAL SYSTEM ===\n"
roadLabel:      .asciiz "Road: "
vehiclesLabel:  .asciiz " | Vehicles: "
waitingLabel:   .asciiz " | Waiting: "
secondsLabel:   .asciiz " sec"
emergencyLabel: .asciiz " | Emergency: "
newline:        .asciiz "\n"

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

# For standalone MARS execution, run from the folder containing traffic.txt.
# The Python runner uses a private working directory for every simulation.
inputFile: .asciiz "./traffic.txt"
fileError: .asciiz "ERROR: Could not read traffic.txt or it has invalid data.\n"
cycleHeading: .asciiz "\n============= CYCLE "
cycleHeadingEnd: .asciiz " =============\n"
arrivalsLabel: .asciiz "Vehicles newly arrived: "
emergencyArrivalsLabel: .asciiz "\nEmergency requests newly arrived: "
emergencyArrivalsSummary: .asciiz "New emergency requests during cycles: "
queueHeading: .asciiz "\nUpdated road queues after cycle:\n"
summaryHeading: .asciiz "\n=========== FINAL SUMMARY ===========\n"
cyclesLabel: .asciiz "Cycles simulated: "
totalServedLabel: .asciiz "Total vehicles served: "
totalArrivalLabel: .asciiz "Total new arrivals: "
totalGreenLabel: .asciiz "Total green time (sec): "
finalLabel: .asciiz "Final road queues:\n"
noService: .asciiz "No road has vehicles at the start of this cycle.\n"
loadedMsg: .asciiz "Traffic data loaded from traffic.txt\n"
priorityHeading: .asciiz "\n--- PRIORITY SCORES ---\n"
scoreSeparator: .asciiz ": "
selectedLabel: .asciiz "\nSelected Road: "
reasonLabel: .asciiz "Selection Reason: "
noRoadMsg: .asciiz "\nNo roads have waiting vehicles.\n"
emergencyReason: .asciiz "Emergency vehicle priority\n"
maxWaitReason: .asciiz "Waiting-time protection (120+ seconds)\n"
normalReason: .asciiz "Highest normal priority score\n"
signalHeading: .asciiz "\n--- ADAPTIVE GREEN-LIGHT PLAN ---\n"
greenLabel: .asciiz "Green signal duration: "
servedLabel: .asciiz "Estimated vehicles served: "
remainingLabel: .asciiz "Estimated vehicles remaining: "
.align 2
inputBuffer: .space 1024
parsePtr:    .word 0
parseEnd:    .word 0

# STEP 6: Store per-cycle results for the output report.
.align 2
historySelected: .space 20       # 5 cycle records (integers)
historyReason:   .space 20
historyGreen:    .space 20
historyServed:   .space 20
historyArrivals: .space 20
historyQueues:   .space 80       # 5 snapshots, 4 roads each

outputFile: .asciiz "./report.txt"
reportOKMsg: .asciiz "\nReport saved: ./report.txt\n"
reportFailMsg: .asciiz "\nERROR: Could not write report.txt. Check the output path.\n"
reportTitle: .asciiz "ADAPTIVE TRAFFIC SIGNAL MANAGEMENT SYSTEM\nSIMULATION REPORT\n\n"
reportCycle: .asciiz "Cycle "
reportSelected: .asciiz " | Selected: "
reportReasonEmergency: .asciiz " (emergency priority)"
reportReasonWaiting: .asciiz " (120+ sec waiting protection)"
reportReasonNormal: .asciiz " (normal priority)"
reportNone: .asciiz "None"
reportGreen: .asciiz " | Green: "
reportServed: .asciiz " sec | Served: "
reportArrivals: .asciiz " | Arrivals: "
reportEmergencyArrivalsLine: .asciiz "Emergency arrivals: "
reportQueues: .asciiz "Queues: "
reportEquals: .asciiz "="
reportSpace: .asciiz "  "
reportDoubleNewline: .asciiz "\n\n"
reportFinalTitle: .asciiz "FINAL SUMMARY\n"
reportCyclesLabel: .asciiz "Cycles simulated: "
reportServedLabel: .asciiz "Total vehicles served: "
reportArrivalsLabel: .asciiz "Total new arrivals: "
reportEmergencySummary: .asciiz "New emergency requests during cycles: "
reportGreenLabel: .asciiz "Total green time (sec): "
reportFinalQueues: .asciiz "Final road queues and waiting counters:\n"
reportVehiclesSep: .asciiz " | Vehicles: "
reportWaitingSep: .asciiz " | Waiting: "
reportEmergencySep: .asciiz " sec | Emergency: "
.align 2
reportWritePtr: .word 0
reportBuffer: .space 4096
numberScratch: .space 16

.text
.globl main
main:
    # Load four initial roads, cycle count and per-cycle arrivals.
    jal  readTrafficFile
    bnez $v0, mainFileError

    li  $v0, 4
    la  $a0, heading
    syscall
    li  $v0, 4
    la  $a0, loadedMsg
    syscall
    jal displayTraffic

    li $s4, 0                   # cycle index (0-based)
    lw $s5, cycleCount         # 1..5, loaded from file
cycleMainLoop:
    beq $s4, $s5, allCyclesDone

    li $v0, 4
    la $a0, cycleHeading
    syscall
    li $v0, 1
    addiu $a0, $s4, 1
    syscall
    li $v0, 4
    la $a0, cycleHeadingEnd
    syscall

    jal calculateAllPriorities
    jal selectPriorityRoad
    move $s0, $v0              # selected road, or -1
    move $s1, $v1              # reason class
    move $a0, $s0
    move $a1, $s1
    jal displayPriorityReport

    move $s2, $zero            # default green duration if no road selected
    move $s3, $zero            # default served vehicles
    bltz $s0, cycleNoService

    sll  $t0, $s0, 2
    la   $t1, vehicleCount
    addu $t1, $t1, $t0
    lw   $s6, 0($t1)           # selected queue before service

    move $a0, $s6
    jal calculateGreenTime
    move $s2, $v0

    move $a0, $s6
    move $a1, $s2
    jal estimateVehiclesServed
    move $s3, $v0

    move $a0, $s2
    move $a1, $s3
    subu $a2, $s6, $s3
    jal displaySignalReport
    j cycleUpdate

cycleNoService:
    li $v0, 4
    la $a0, noService
    syscall

cycleUpdate:
    # updateTrafficData(selected, served, green, cycleIndex)
    move $a0, $s0
    move $a1, $s3
    move $a2, $s2
    move $a3, $s4
    jal updateTrafficData
    move $s7, $v0              # number of new vehicles in this cycle

    # Accumulate project statistics across all cycles.
    lw   $t0, totalServed
    addu $t0, $t0, $s3
    sw   $t0, totalServed
    lw   $t0, totalArrivals
    addu $t0, $t0, $s7
    sw   $t0, totalArrivals
    lw   $t0, totalGreen
    addu $t0, $t0, $s2
    sw   $t0, totalGreen

    li $v0, 4
    la $a0, arrivalsLabel
    syscall
    li $v0, 1
    move $a0, $s7
    syscall
    # Display new emergency requests, which affect NEXT cycle.
    move $a0, $s4
    jal displayEmergencyArrivals
    li $v0, 4
    la $a0, queueHeading
    syscall
    jal displayTraffic

    # Save cycle results for the report file after queue updates.
    sll  $t0, $s4, 2
    la   $t1, historySelected
    addu $t1, $t1, $t0
    sw   $s0, 0($t1)
    la   $t1, historyReason
    addu $t1, $t1, $t0
    sw   $s1, 0($t1)
    la   $t1, historyGreen
    addu $t1, $t1, $t0
    sw   $s2, 0($t1)
    la   $t1, historyServed
    addu $t1, $t1, $t0
    sw   $s3, 0($t1)
    la   $t1, historyArrivals
    addu $t1, $t1, $t0
    sw   $s7, 0($t1)

    # Record all four queues after this cycle: 16 bytes per snapshot.
    sll  $t0, $s4, 4
    la   $t1, historyQueues
    addu $t1, $t1, $t0
    la   $t2, vehicleCount
    lw   $t3, 0($t2)
    sw   $t3, 0($t1)
    lw   $t3, 4($t2)
    sw   $t3, 4($t1)
    lw   $t3, 8($t2)
    sw   $t3, 8($t1)
    lw   $t3, 12($t2)
    sw   $t3, 12($t1)

    addiu $s4, $s4, 1
    j cycleMainLoop

allCyclesDone:
    jal displayFinalSummary
    jal generateReport
    bnez $v0, mainReportError
    li $v0, 4
    la $a0, reportOKMsg
    syscall
    li $v0, 10
    syscall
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

# Displays road data for indices 0 to 3.
# Uses temporary registers ($t0-$t2) only.
displayTraffic:
    li $t0, 0                    # road index = 0

trafficLoop:
    li  $t2, 4
    beq $t0, $t2, trafficDone   # stop after 4 roads
    sll $t1, $t0, 2              # offset = index * 4 bytes

    # "Road: "
    li $v0, 4
    la $a0, roadLabel
    syscall

    # Print the road name from an array of addresses
    la   $t2, roadNames
    addu $t2, $t2, $t1
    lw   $a0, 0($t2)
    li   $v0, 4
    syscall

    # " | Vehicles: "
    li $v0, 4
    la $a0, vehiclesLabel
    syscall

    # Print vehicleCount[index]
    la   $t2, vehicleCount
    addu $t2, $t2, $t1
    lw   $a0, 0($t2)
    li   $v0, 1
    syscall

    # " | Waiting: "
    li $v0, 4
    la $a0, waitingLabel
    syscall

    # Print waitingTime[index]
    la   $t2, waitingTime
    addu $t2, $t2, $t1
    lw   $a0, 0($t2)
    li   $v0, 1
    syscall

    li $v0, 4
    la $a0, secondsLabel
    syscall

    # " | Emergency: "
    li $v0, 4
    la $a0, emergencyLabel
    syscall

    # Print emergencyFlag[index]
    la   $t2, emergencyFlag
    addu $t2, $t2, $t1
    lw   $a0, 0($t2)
    li   $v0, 1
    syscall

    # Start a new output line
    li $v0, 4
    la $a0, newline
    syscall

    addiu $t0, $t0, 1
    j trafficLoop

trafficDone:
    jr $ra

# ---------------------------------------------------------------------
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

# selectPriorityRoad() -> $v0: index (0..3), -1 if all empty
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

# displayPriorityReport($a0=selectedIndex, $a1=selectionClass)
displayPriorityReport:
    addiu $sp, $sp, -16
    sw $s0, 0($sp)
    sw $s1, 4($sp)
    sw $s2, 8($sp)
    sw $ra, 12($sp)
    move $s0, $a0
    move $s1, $a1

    li $v0, 4
    la $a0, priorityHeading
    syscall
    li $s2, 0
showScoresLoop:
    li  $t0, 4
    beq $s2, $t0, showScoresDone
    sll $t0, $s2, 2
    la $t1, roadNames
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    li $v0, 4
    syscall

    li $v0, 4
    la $a0, scoreSeparator
    syscall

    sll $t0, $s2, 2
    la $t1, priorityScore
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    li $v0, 1
    syscall

    li $v0, 4
    la $a0, newline
    syscall
    addiu $s2, $s2, 1
    j showScoresLoop

showScoresDone:
    bltz $s0, reportNoRoad
    li $v0, 4
    la $a0, selectedLabel
    syscall
    sll $t0, $s0, 2
    la $t1, roadNames
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    li $v0, 4
    syscall
    li $v0, 4
    la $a0, newline
    syscall
    li $v0, 4
    la $a0, reasonLabel
    syscall
    li $t0, 3
    beq $s1, $t0, reportEmergency
    li $t0, 2
    beq $s1, $t0, reportMaxWait
    la $a0, normalReason
    j reportPrintReason
reportEmergency:
    la $a0, emergencyReason
    j reportPrintReason
reportMaxWait:
    la $a0, maxWaitReason
reportPrintReason:
    li $v0, 4
    syscall
    j reportDone
reportNoRoad:
    li $v0, 4
    la $a0, noRoadMsg
    syscall
reportDone:
    lw $s0, 0($sp)
    lw $s1, 4($sp)
    lw $s2, 8($sp)
    lw $ra, 12($sp)
    addiu $sp, $sp, 16
    jr $ra

# ---------------------------------------------------------------------
# STEP 4: ADAPTIVE GREEN SIGNAL DURATION (single simulation cycle)
# ---------------------------------------------------------------------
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

# displaySignalReport($a0=greenSeconds, $a1=served, $a2=remaining)
# Arguments saved in callee-saved registers so syscalls cannot replace them.
displaySignalReport:
    addiu $sp, $sp, -12
    sw    $s0, 0($sp)
    sw    $s1, 4($sp)
    sw    $s2, 8($sp)
    move  $s0, $a0
    move  $s1, $a1
    move  $s2, $a2

    li    $v0, 4
    la    $a0, signalHeading
    syscall
    li    $v0, 4
    la    $a0, greenLabel
    syscall
    li    $v0, 1
    move  $a0, $s0
    syscall
    li    $v0, 4
    la    $a0, secondsLabel
    syscall
    li    $v0, 4
    la    $a0, newline
    syscall

    li    $v0, 4
    la    $a0, servedLabel
    syscall
    li    $v0, 1
    move  $a0, $s1
    syscall
    li    $v0, 4
    la    $a0, newline
    syscall

    li    $v0, 4
    la    $a0, remainingLabel
    syscall
    li    $v0, 1
    move  $a0, $s2
    syscall
    li    $v0, 4
    la    $a0, newline
    syscall

    lw    $s0, 0($sp)
    lw    $s1, 4($sp)
    lw    $s2, 8($sp)
    addiu $sp, $sp, 12
    jr    $ra

# ---------------------------------------------------------------------
# STEP 5: QUEUE AND WAITING-TIME UPDATES
# ---------------------------------------------------------------------
# updateTrafficData($a0=selected -1..3, $a1=served,
#                   $a2=greenSeconds, $a3=cycleIndex)
# returns $v0=number of arriving vehicles this cycle.
# Rules:
# - Selected road loses served vehicles and has its waiting counter reset.
# - A selected emergency request is considered served and cleared.
# - Other nonempty roads add greenSeconds to their waiting counters.
# - New arrivals are added after the green phase.
# - New emergency arrivals become pending requests for the NEXT cycle.
# - Empty roads have zero waiting time (new arrivals start at zero).
# - Other emergency requests persist until their road is selected.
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

# displayEmergencyArrivals($a0=cycleIndex 0..4)
# Prints the four new emergency flags for the cycle just completed.
displayEmergencyArrivals:
    addiu $sp, $sp, -12
    sw $s0, 0($sp)
    sw $s1, 4($sp)
    sw $ra, 8($sp)
    move $s0, $a0
    li $v0, 4
    la $a0, emergencyArrivalsLabel
    syscall
    li $s1, 0
showEmergencyArrivalsLoop:
    li $t0, 4
    beq $s1, $t0, showEmergencyArrivalsDone
    sll $t0, $s1, 2
    la $t1, roadNames
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    li $v0, 4
    syscall
    li $v0, 4
    la $a0, reportEquals
    syscall
    sll $t0, $s0, 2
    addu $t0, $t0, $s1
    sll $t0, $t0, 2
    la $t1, arrivalEmergencyData
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    li $v0, 1
    syscall
    li $v0, 4
    la $a0, reportSpace
    syscall
    addiu $s1, $s1, 1
    j showEmergencyArrivalsLoop
showEmergencyArrivalsDone:
    li $v0, 4
    la $a0, newline
    syscall
    lw $s0, 0($sp)
    lw $s1, 4($sp)
    lw $ra, 8($sp)
    addiu $sp, $sp, 12
    jr $ra

# displayFinalSummary() shows the aggregate results and queues.
displayFinalSummary:
    addiu $sp, $sp, -4
    sw $ra, 0($sp)

    li $v0, 4
    la $a0, summaryHeading
    syscall

    li $v0, 4
    la $a0, cyclesLabel
    syscall
    li $v0, 1
    lw $a0, cycleCount
    syscall
    li $v0, 4
    la $a0, newline
    syscall

    li $v0, 4
    la $a0, totalServedLabel
    syscall
    li $v0, 1
    lw $a0, totalServed
    syscall
    li $v0, 4
    la $a0, newline
    syscall

    li $v0, 4
    la $a0, totalArrivalLabel
    syscall
    li $v0, 1
    lw $a0, totalArrivals
    syscall
    li $v0, 4
    la $a0, newline
    syscall

    li $v0, 4
    la $a0, emergencyArrivalsSummary
    syscall
    li $v0, 1
    lw $a0, totalNewEmergencies
    syscall
    li $v0, 4
    la $a0, newline
    syscall

    li $v0, 4
    la $a0, totalGreenLabel
    syscall
    li $v0, 1
    lw $a0, totalGreen
    syscall
    li $v0, 4
    la $a0, newline
    syscall

    li $v0, 4
    la $a0, finalLabel
    syscall
    jal displayTraffic

    lw $ra, 0($sp)
    addiu $sp, $sp, 4
    jr $ra


# ---------------------------------------------------------------------
# STEP 6: WRITE TEXT REPORT USING MARS SYSCALLS 13, 15 AND 16
# ---------------------------------------------------------------------
# All report text is assembled in a 4096-byte in-memory buffer.
# The output is written once at the end to report.txt.
# generateReport() -> $v0: 0 on success, -1 on failure.
generateReport:
    addiu $sp, $sp, -20
    sw $s0, 0($sp)
    sw $s1, 4($sp)
    sw $s2, 8($sp)
    sw $s3, 12($sp)
    sw $ra, 16($sp)

    la $t0, reportBuffer
    sw $t0, reportWritePtr
    la $a0, reportTitle
    jal appendString

    li $s0, 0                    # cycle index
reportCycleLoop:
    lw $t0, cycleCount
    beq $s0, $t0, reportCycleDone

    la $a0, reportCycle
    jal appendString
    addiu $a0, $s0, 1
    jal appendNumber
    la $a0, reportSelected
    jal appendString

    sll $t0, $s0, 2
    la $t1, historySelected
    addu $t1, $t1, $t0
    lw $t2, 0($t1)
    bltz $t2, reportNoSelection
    sll $t2, $t2, 2
    la $t1, roadNames
    addu $t1, $t1, $t2
    lw $a0, 0($t1)
    jal appendString
    j reportSelectionReason
reportNoSelection:
    la $a0, reportNone
    jal appendString
    j reportAfterReason
reportSelectionReason:
    sll $t0, $s0, 2
    la $t1, historyReason
    addu $t1, $t1, $t0
    lw $t2, 0($t1)
    li $t3, 3
    beq $t2, $t3, reportEmergencyReason
    li $t3, 2
    beq $t2, $t3, reportWaitingReason
    la $a0, reportReasonNormal
    j reportAppendReason
reportEmergencyReason:
    la $a0, reportReasonEmergency
    j reportAppendReason
reportWaitingReason:
    la $a0, reportReasonWaiting
reportAppendReason:
    jal appendString
reportAfterReason:
    la $a0, reportGreen
    jal appendString
    sll $t0, $s0, 2
    la $t1, historyGreen
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendNumber

    la $a0, reportServed
    jal appendString
    sll $t0, $s0, 2
    la $t1, historyServed
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendNumber

    la $a0, reportArrivals
    jal appendString
    sll $t0, $s0, 2
    la $t1, historyArrivals
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendNumber

    la $a0, newline
    jal appendString
    la $a0, reportQueues
    jal appendString

    li $s1, 0                    # road index within snapshot
reportHistoryRoadLoop:
    li $t0, 4
    beq $s1, $t0, reportHistoryRoadDone
    sll $t0, $s1, 2
    la $t1, roadNames
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendString
    la $a0, reportEquals
    jal appendString

    sll $t0, $s0, 4              # cycle * 16 bytes
    sll $t1, $s1, 2              # road * 4 bytes
    addu $t0, $t0, $t1
    la $t1, historyQueues
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendNumber
    la $a0, reportSpace
    jal appendString

    addiu $s1, $s1, 1
    j reportHistoryRoadLoop
reportHistoryRoadDone:
    la $a0, newline
    jal appendString
    la $a0, reportEmergencyArrivalsLine
    jal appendString
    li $s1, 0
reportCycleEmergencyLoop:
    li $t0, 4
    beq $s1, $t0, reportCycleEmergencyDone
    sll $t0, $s1, 2
    la $t1, roadNames
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendString
    la $a0, reportEquals
    jal appendString
    sll $t0, $s0, 2
    addu $t0, $t0, $s1
    sll $t0, $t0, 2
    la $t1, arrivalEmergencyData
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendNumber
    la $a0, reportSpace
    jal appendString
    addiu $s1, $s1, 1
    j reportCycleEmergencyLoop
reportCycleEmergencyDone:
    la $a0, reportDoubleNewline
    jal appendString
    addiu $s0, $s0, 1
    j reportCycleLoop

reportCycleDone:
    la $a0, reportFinalTitle
    jal appendString
    la $a0, reportCyclesLabel
    jal appendString
    lw $a0, cycleCount
    jal appendNumber
    la $a0, newline
    jal appendString

    la $a0, reportServedLabel
    jal appendString
    lw $a0, totalServed
    jal appendNumber
    la $a0, newline
    jal appendString

    la $a0, reportArrivalsLabel
    jal appendString
    lw $a0, totalArrivals
    jal appendNumber
    la $a0, newline
    jal appendString

    la $a0, reportEmergencySummary
    jal appendString
    lw $a0, totalNewEmergencies
    jal appendNumber
    la $a0, newline
    jal appendString

    la $a0, reportGreenLabel
    jal appendString
    lw $a0, totalGreen
    jal appendNumber
    la $a0, newline
    jal appendString
    la $a0, reportFinalQueues
    jal appendString

    li $s1, 0
reportFinalRoadLoop:
    li $t0, 4
    beq $s1, $t0, reportWriteFile
    sll $t0, $s1, 2
    la $t1, roadNames
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendString

    la $a0, reportVehiclesSep
    jal appendString
    sll $t0, $s1, 2
    la $t1, vehicleCount
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendNumber

    la $a0, reportWaitingSep
    jal appendString
    sll $t0, $s1, 2
    la $t1, waitingTime
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendNumber

    la $a0, reportEmergencySep
    jal appendString
    sll $t0, $s1, 2
    la $t1, emergencyFlag
    addu $t1, $t1, $t0
    lw $a0, 0($t1)
    jal appendNumber
    la $a0, newline
    jal appendString
    addiu $s1, $s1, 1
    j reportFinalRoadLoop

reportWriteFile:
    # Open for write (flag 1 creates/truncates in MARS).
    li $v0, 13
    la $a0, outputFile
    li $a1, 1
    move $a2, $zero
    syscall
    bltz $v0, reportWriteFail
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
    bne $s0, $s3, reportWriteFail
    move $v0, $zero
    j reportEnd
reportWriteFail:
    li $v0, -1
reportEnd:
    lw $s0, 0($sp)
    lw $s1, 4($sp)
    lw $s2, 8($sp)
    lw $s3, 12($sp)
    lw $ra, 16($sp)
    addiu $sp, $sp, 20
    jr $ra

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
