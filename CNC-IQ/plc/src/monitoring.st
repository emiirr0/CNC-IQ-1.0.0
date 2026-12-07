(* CNC-IQ v2 read-only monitoring logic. No machine outputs or motion commands are mapped. *)
PROGRAM Monitoring
VAR
    SpindleRpm AT %QW0 : UINT;
    FeedRate AT %QW1 : UINT;
    XPosition AT %QW2 : UINT;
    YPosition AT %QW3 : UINT;
    ZPosition AT %QW4 : UINT;
    SpindleLoad AT %QW5 : UINT;
    ToolLife AT %QW6 : UINT;
    CycleTime AT %QW7 : UINT;
    MachineStatus AT %QW8 : UINT;
    SensorStatus AT %QW9 : UINT;
    Vibration AT %QW10 : UINT;
    CoolantTemperature AT %QW11 : UINT;
    ProductionCounter AT %QW12 : UINT;
    PlcReady AT %QW13 : UINT;
    PlcAlarmCode AT %QW14 : UINT;
    PlcState AT %QW15 : UINT;
    DataValid : BOOL;
    SensorFault : BOOL;
    HeartbeatNow : BOOL;
    HeartbeatChanged : BOOL;
    HeartbeatSeen : BOOL := FALSE;
    LastHeartbeat : BOOL := FALSE;
    SimulatedEstop : BOOL;
    VibrationHigh : BOOL;
    LoadHigh : BOOL;
    ToolExpired : BOOL;
    HeartbeatTimer : TON;
    HeartbeatStale : BOOL;
END_VAR

DataValid := (SensorStatus AND 1) <> 0;
SensorFault := (SensorStatus AND 2) <> 0;
HeartbeatNow := (SensorStatus AND 4) <> 0;
SimulatedEstop := (SensorStatus AND 8) <> 0;
IF NOT HeartbeatSeen THEN
    LastHeartbeat := HeartbeatNow;
    HeartbeatSeen := TRUE;
    HeartbeatChanged := TRUE;
ELSE
    HeartbeatChanged := HeartbeatNow <> LastHeartbeat;
    IF HeartbeatChanged THEN LastHeartbeat := HeartbeatNow; END_IF;
END_IF;
HeartbeatTimer(IN := NOT HeartbeatChanged, PT := T#3S);
HeartbeatStale := HeartbeatTimer.Q;
VibrationHigh := Vibration > 450;
LoadHigh := SpindleLoad > 900;
ToolExpired := ToolLife = 0;

PlcReady := 0;
PlcAlarmCode := 0;
PlcState := 0;
IF SimulatedEstop THEN PlcAlarmCode := 1001; PlcState := 2;
ELSIF NOT DataValid THEN PlcAlarmCode := 1002; PlcState := 2;
ELSIF SensorFault THEN PlcAlarmCode := 1003; PlcState := 2;
ELSIF HeartbeatStale THEN PlcAlarmCode := 1004; PlcState := 2;
ELSIF VibrationHigh THEN PlcAlarmCode := 1101; PlcState := 2;
ELSIF LoadHigh THEN PlcAlarmCode := 1102; PlcState := 2;
ELSIF ToolExpired THEN PlcAlarmCode := 1103; PlcState := 2;
ELSE PlcReady := 1; PlcState := 1;
END_IF;
END_PROGRAM
