MODULE F3_Forge
  !****************************************************************
  ! Deccan Precision Forgings, Chakan - Forge line F3, press loader
  ! Induction heater -> 1,600 t mechanical forging press
  ! Part: connecting rod, 38MnVS6, billet dia 50 x 150 mm, 2.3 kg
  ! IRB 2600-12/1.65 Foundry Plus 2, IRC5, RobotWare 6.15
  !
  ! Rev 12  2025-12-04  speed capped to 75% per CAPA-F3-2025-11
  ! Rev 11  2025-06-20  pyrometer re-check at the pick (QA-F3-04)
  ! Rev 10  2024-11-08  press permit moved after the die exit
  !
  ! (Synthetic: written in the style of an integrator's press-loader
  !  program for the SHODH demo cell. Not from a real plant.)
  !****************************************************************

  PERS tooldata tTong:=[TRUE,[[0,0,240],[1,0,0,0]],[5.6,[0,0,95],[1,0,0,0],0,0,0]];
  PERS loaddata lBillet:=[2.3,[0,0,60],[1,0,0,0],0,0,0];

  CONST jointtarget jHome:=[[0,0,0,0,30,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
  CONST robtarget pBillet:=[[550,-800,700],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
  CONST robtarget pPressFront:=[[600,300,950],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
  CONST robtarget pDie:=[[1080,250,800],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
  CONST robtarget pScrap:=[[-150,-750,450],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];

  VAR bool bTempOk:=FALSE;
  VAR num nForged:=0;
  VAR num nScrap:=0;

  PROC main()
    ConfJ \Off;
    ConfL \Off;
    AccSet 75, 75;
    VelSet 75, 1000;          ! CAPA-F3-2025-11: 75% until the tong jaw retrofit
    Reset doBilletTaken;
    Reset doRobotClear;
    WHILE TRUE DO
      LoadCycle;
    ENDWHILE
  ENDPROC

  PROC LoadCycle()
    MoveAbsJ jHome, v1000, fine, tTong;
    ! never pick a hot billet before the die is open: it cools in the tong
    WaitDI diRamTDC, 1 \MaxTime:=20;
    WaitDI diBilletReady, 1 \MaxTime:=40;
    PickBillet;
    bTempOk := DInput(diBilletTempOk) = 1;
    IF bTempOk THEN
      MoveJ pPressFront, v1000, z50, tTong;
      ! never enter the die unless the ram is at TDC (SOP-F3-02)
      IF DInput(diRamTDC) <> 1 THEN
        ErrWrite "F3 interlock", "ram not at TDC - die entry refused";
        Stop;
      ENDIF
      MoveL Offs(pDie,0,0,150), v1000, z10, tTong;
      MoveL pDie, v200, fine, tTong;
      WaitTime 0.2;             ! let the billet drop into the impression
      TongOpen;
      MoveL Offs(pDie,0,0,150), v500, z10, tTong;
      MoveL pPressFront, v1000, z50, tTong;
      ! robot clear of the die: the press may strike
      SetDO doRobotClear, 1;
      WaitDI diForgeDone, 1 \MaxTime:=15;
      SetDO doRobotClear, 0;  ! SHODH: drop the permit once diForgeDone has answered (SOP-F3-02, PRS-F3#handshake)
      nForged := nForged + 1;
    ELSE
      ScrapBillet;
    ENDIF
  ENDPROC

  PROC PickBillet()
    MoveJ Offs(pBillet,0,0,150), v1000, z50, tTong;
    MoveL pBillet, v200, fine, tTong;
    TongClose;
    PulseDO \PLength:=0.5, doBilletTaken;
    MoveL Offs(pBillet,0,0,200), v1000, z10, tTong;
  ENDPROC

  PROC ScrapBillet()
    ! QA-F3-04: a billet outside the forging window never goes into the die
    MoveJ Offs(pScrap,0,0,150), v1000, z50, tTong;
    MoveL pScrap, v500, fine, tTong;
    TongOpen;
    MoveL Offs(pScrap,0,0,150), v500, z10, tTong;
    nScrap := nScrap + 1;
  ENDPROC

  PROC TongClose()
    SetDO doTongClose, 1;
    WaitTime 0.45;
    GripLoad lBillet;
  ENDPROC

  PROC TongOpen()
    SetDO doTongClose, 0;
    WaitTime 0.45;
    GripLoad load0;
  ENDPROC
ENDMODULE
