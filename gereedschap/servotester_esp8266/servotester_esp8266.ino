// Servotester op een ESP8266 (NodeMCU / Wemos D1 mini), los van de boot.
// Signaal op D1 (GPIO5). Servo-plus NIET aan de ESP, maar aan een eigen 6 V.
// Seriele monitor 115200, commando's (Enter erachter):
//   z1000  zwaaien: glijdend van laag naar hoog in 1000 ms per slag (zoals de firmware)
//   s1000  sprongen: elke 1000 ms meteen naar de andere kant (zwaarste test)
//   p1500  vaste stand 1500 us
//   l1000  ondergrens in us      h2000  bovengrens in us
#include <Servo.h>

const int PIN = 5;  // D1
Servo servo;

char modus = 'z';
long laag = 1000, hoog = 2000, slagMs = 1000, vast = 1500;
unsigned long t0;
long vorigeSlag = -1;

void setup() {
  Serial.begin(115200);
  servo.attach(PIN, 500, 2500);
  servo.writeMicroseconds(1500);
  delay(1500);
  Serial.println("\nServotester. z1000 / s1000 / p1500 / l1000 / h2000");
  t0 = millis();
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (strchr("zsplh", c)) {
      long v = Serial.parseInt();
      if (c == 'z' || c == 's') { modus = c; if (v >= 100) slagMs = v; t0 = millis(); vorigeSlag = -1; }
      else if (c == 'p') { modus = 'p'; vast = constrain(v, 500, 2500); }
      else if (c == 'l') laag = constrain(v, 500, 2500);
      else if (c == 'h') hoog = constrain(v, 500, 2500);
      Serial.printf("modus %c, laag %ld, hoog %ld, slag %ld ms, vast %ld\n", modus, laag, hoog, slagMs, vast);
    }
  }

  unsigned long t = millis() - t0;
  long us;
  if (modus == 'p') {
    us = vast;
  } else {
    long slag = t / slagMs;
    long fase = t % slagMs;
    bool omhoog = (slag % 2 == 0);
    if (modus == 's') us = omhoog ? hoog : laag;
    else us = omhoog ? laag + (hoog - laag) * fase / slagMs
                     : hoog - (hoog - laag) * fase / slagMs;
    if (slag != vorigeSlag) {
      vorigeSlag = slag;
      Serial.printf("slag %ld  (%lu s)\n", slag, t / 1000);
    }
  }
  servo.writeMicroseconds(us);
  delay(20);
}

