MODULE A7_Hinge
  !****************************************************************
  ! Sahyadri Motors, Chakan - Line A7, station 3
  ! Front-door hinge set + bolt rundown on the body-in-white
  ! IRB 2600-12/1.65, IRC5, RobotWare 6.15
  !
  ! Rev 7  2025-11-18  speed capped to 80% per CAPA-2025-07
  ! Rev 6  2025-03-02  andon call on a failed torque (QA-2026-02 draft)
  ! Rev 5  2024-09-14  line release handshake moved into the cycle
  !
  ! (Synthetic: written in the style of an integrator's station
  !  program for the SHODH demo cell. Not from a real plant.)
  !****************************************************************

  PERS tooldata tHingeGrip:=[TRUE,[[0,0,180],[1,0,0,0]],[2.4,[0,0,80],[1,0,0,0],0,0,0]];
  PERS loaddata lHinge:=[4.2,[0,0,80],[1,0,0,0],0,0,0];

  CONST jointtarget jHome:=[[0,0,0,0,30,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
  CONST robtarget pFeeder:=[[550,-600,250],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
  CONST robtarget pStandby:=[[300,-250,850],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
  CONST robtarget pHingeFace:=[[750,350,950],[0,0.707107,0.707107,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];

  VAR bool bTorqueOk:=FALSE;
  VAR num nCars:=0;

  PROC main()
    ConfJ \Off;
    ConfL \Off;
    AccSet 80, 80;
    VelSet 80, 1000;          ! CAPA-2025-07: 80% until the gripper retrofit
    Reset doNutStart;
    Reset doAndonCall;
    WHILE TRUE DO
      HingeCycle;
    ENDWHILE
  ENDPROC

  PROC HingeCycle()
    MoveAbsJ jHome, v1000, fine, tHingeGrip;
    WaitDI diBodyInStn, 1 \MaxTime:=40;
    SetDO doFixtureClamp, 1;
    PickHinge;
    MoveJ pStandby, v1000, z50, tHingeGrip;
    ! never enter the body unless the line is stopped (SOP-A7-01)
    WaitDI diLineStopped, 1 \MaxTime:=30;
    IF DInput(diLineStopped) <> 1 THEN
      ErrWrite "A7-3 interlock", "line not stopped - body entry refused";
      Stop;
    ENDIF
    MoveJ Offs(pHingeFace,-120,0,50), v500, z10, tHingeGrip;
    IF DInput(diLineStopped) <> 1 THEN
      ErrWrite "A7-3 interlock", "line not stopped - body entry refused";
      Stop;
    ENDIF
    MoveL pHingeFace, v100, fine, tHingeGrip;
    WaitTime 0.4;             ! let the hinge seat on the locating pins
    SetDO doNutStart, 1;
    WaitDI diNutDone, 1 \MaxTime:=20;
    WaitTime 0.3;
    bTorqueOk := DInput(diTorqueOk) = 1;
    IF bTorqueOk THEN
      GripOpen;
      SetDO doNutStart, 0;
      MoveL Offs(pHingeFace,-320,0,150), v200, z10, tHingeGrip;
      SetDO doFixtureClamp, 0;
      SetDO doLineRelease, 1;
      MoveJ pStandby, v1000, z50, tHingeGrip;
      WaitDI diBodyInStn, 0 \MaxTime:=30;  ! SHODH: wait for the part to leave the station
      SetDO doLineRelease, 0;  ! SHODH: drop the release before the next part (SOP-A7-01)
      nCars := nCars + 1;
    ELSE
      TorqueFault;
    ENDIF
  ENDPROC

  PROC PickHinge()
    MoveJ Offs(pFeeder,0,0,150), v1000, z50, tHingeGrip;
    MoveL pFeeder, v200, fine, tHingeGrip;
    GripClose;
    MoveL Offs(pFeeder,0,0,200), v200, z10, tHingeGrip;
  ENDPROC

  PROC TorqueFault()
    ! QA-2026-02: a failed joint holds the body; call the operator
    SetDO doAndonCall, 1;
    SetDO doNutStart, 0;
    GripOpen;
    MoveL Offs(pHingeFace,-320,0,150), v200, z10, tHingeGrip;
    MoveJ pStandby, v1000, z50, tHingeGrip;
    WaitDI diOpAck, 1 \MaxTime:=300;
    SetDO doAndonCall, 0;
  ENDPROC

  PROC GripClose()
    SetDO doGripClose, 1;
    WaitTime 0.45;
    GripLoad lHinge;
  ENDPROC

  PROC GripOpen()
    SetDO doGripClose, 0;
    WaitTime 0.45;
    GripLoad load0;
  ENDPROC
ENDMODULE
