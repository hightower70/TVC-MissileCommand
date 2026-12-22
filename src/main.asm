;=============================================================================
; MISSILE COMMAND for the Videoton TV-Computer
; Port of the arcade game logic (rev 3), see game.a80 / screens.a80.
;
; Controls: joystick / cursor keys move the crosshairs, fire or SPACE launches
; from the nearest silo with ABMs, A / S / D launch from the left / centre /
; right silo.  1 / 2 start a one / two player game (free play).
;=============================================================================
        DEVICE NONE

        org     PROGRAM_START_ADDRESS           ; $19EF

;-----------------------------------------------------------------------------
; BASIC autostart stub:  1 X=USR(6693)
;-----------------------------------------------------------------------------
        db      $0f,$01,$00,$58,$9a,"USR",$96,"6693",$95,$ff
        db      $00
        ds      38

;=============================================================================
; Entry (must equal the USR() address above)
;=============================================================================
entry:
        ASSERT  entry == 6693

        ld      c, GMODE_GFX4                    ; Graphics-4 mode via ROM
        rst     30h
        db      RST_VMODE

        di
        ld      sp, 0                            ; stack at the top of U3
        ld      a, PAGE_GAME                     ; U0 U1 VID U3
        ld      (P_SAVE), a
        out     (PAGE_REG), a

        xor     a                                ; black border
        ld      (BORDER_VAR), a
        out     (BORDER_PORT), a

        call    InitGfxTables
        call    ClearVideo
        ld      a, r
        ld      (rnd_seed), a
        ld      a, FN_SHOW_TITLE
        ld      (func_index), a
        call    InitSound
        call    InitMouse
        call    InstallIRQ

;-----------------------------------------------------------------------------
; Main loop: one game frame per video frame (arcade: one per VBLANK)
;-----------------------------------------------------------------------------
MainLoop:
        xor     a
        ld      (frame_fresh), a
        ld      hl, 0                           ; watchdog: ~3 frames of waiting
.wait:  ld      a, (exec_flag)
        or      a
        jr      nz, .go
        ld      a, 1                            ; waited: the frame starts now
        ld      (frame_fresh), a
        dec     hl
        ld      a, h
        or      l
        jr      nz, .wait
        call    RearmIRQ                        ; the interrupt chain was lost
        jr      MainLoop
.go:
        xor     a
        ld      (exec_flag), a
        ld      a, (play_mode_flag)             ; attract scroll before anything
        or      a                               ; else (see ScrollText)
        call    z, ScrollText
        call    StateMachine
        call    ScrollAndChkStart
        jr      MainLoop

; ScrollAndChkStart - start keys, score / 1UP refresh
ScrollAndChkStart:
        ld      a, (play_mode_flag)
        or      a
        jr      nz, .notfree
        ld      hl, start_keys
        ld      a, (hl)
        ld      (hl), 0
        and     3
        jr      z, .notfree
        and     2                               ; '2' -> two players
        rrca
        ld      (num_players), a
        ld      a, $ff
        ld      (play_mode_flag), a
        ld      a, FN_INIT_GAME
        ld      (func_index), a
.notfree:
        ld      hl, game_frame_ctr
        inc     (hl)
        ld      a, (exec_flag)                  ; slow frame?
        or      a
        ret     nz
        ld      a, (score_dirty_flag)
        or      a
        jr      z, .indic
        ld      a, (cur_plyr_num)
        ld      e, a
        call    PrintPlyrScore
.indic: ld      a, (indic_phase_counter)
        or      a
        ret     nz
        call    UpdateFlashIndic
        ld      a, (draw_1up_flag)
        xor     1
        ld      (draw_1up_flag), a
        ld      a, 10
        jr      z, .set
        ld      a, 50
.set:   ld      (indic_phase_counter), a
        ret
