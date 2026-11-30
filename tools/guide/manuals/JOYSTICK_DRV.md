# Joystick driver

`JOYSTICK.DRV` reads joysticks and paddles plugged into the PC's game port.
You set your stick up once, on the Control Panel's **Joystick** page, and
every game that supports a stick reads it the same way, already calibrated.

## Which controllers

- A **2-button joystick**, the usual PC stick.
- **Two 2-button joysticks** on a Y-cable, or the two sticks of a dual-port
  game card.
- A **4-button joystick**.
- A **flight stick** with a throttle and rudder.
- A **CH FlightStick Pro** or a **ThrustMaster FCS**, whose hat switch is
  read as eight directions.

Paddles work as the axes of a stick.

## Turning it on

Plug the joystick into the game port and start the computer. The driver
looks for a stick as the system starts, and when one answers it is loaded by
itself. If you plug the stick in later, open the **Control Panel**, choose
**Drivers**, find **Joystick** in the list and tick it. Close the Control
Panel to keep the choice for the next start.

## The Joystick page

Once the driver is loaded, the Control Panel's list has a **Joystick** page.

- The **stick** box shows where the stick is, as a dot on a crosshair, with
  its position from -127 to +127 and the raw count the port gave. The dashed
  square in the middle is the dead zone. The button lamps light while a
  button is held.
- **Controller** chooses the type from the list above. The page shows the
  second stick, or a flight stick's throttle and rudder bars, when the type
  has them.
- **Dead zone** is how far the stick may move from the centre before a game
  sees it move. Use **+** and **-**; raise it if a resting stick drifts.
- **Invert Y axis** swaps up and down, and **Swap sticks A and B** treats the
  second stick as the first.
- The line at the bottom says whether a stick was found and how long a
  reading took.

## Calibrating

A stick works before you calibrate it, but every stick is a little
different, so calibrate it once for full, even travel. Click
**Calibrate...** and follow the three steps: move the stick to the **upper
left** corner and press a stick button (or Enter), then to the **lower
right** corner and press a button, then let it go to the **centre** and press
a button. **Back** returns to the step before and **Cancel** keeps the old
calibration. **Reset** forgets the calibration.

## Games that use it

WireBall, Arkanoid, 1942, Pac-Man and Q*bert in the Arcade, and the C64 and
Apple II programs read the stick. In every one of them the keys still work
as well, and whichever you moved last is the one that counts.

## Good to know

- A reading takes about two thousandths of a second on a 4.77MHz PC, which is
  why a game reads the stick only as often as it needs to.
- It uses about 11K of memory while loaded.
- It is on the 720KB, 1.44MB and 1.2MB system disks. It is not on the 360KB
  system disk, which is full: on a PC or XT with 360KB drives, copy
  `JOYSTICK.DRV` from another system disk into the `SYSTEM` folder of your
  start-up disk. The build for emulators and the small system for 128KB
  machines leave it off.
