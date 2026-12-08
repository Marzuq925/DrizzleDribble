
#include <Arduino.h>
#include <stdio.h>
#include <string.h>

constexpr int BAUD_RATE = 115200;

// Add additional GPIO pins here to expand to 16 solenoids.
// GPIO 34 and 35 replaced with 21 and 22.
// 26, 25

constexpr uint8_t SOLENOID_PINS[] = {
    13, 12, 14, 27,
    26, 25, 33, 32,
    21, 22, 15, 18
};

constexpr int NUM_SOLENOIDS =
    sizeof(SOLENOID_PINS) / sizeof(SOLENOID_PINS[0]);

constexpr uint32_t REST_TIME = 50;
constexpr uint32_t MIN_ONTIME = 20;
constexpr uint32_t MAX_ONTIME = 1000;

struct Solenoid {
    bool active = false;
    bool hasPlayed = false;
    uint32_t startTime = 0;
    uint32_t duration = 0;
    uint32_t lastOffTime = 0;
};

Solenoid solenoids[NUM_SOLENOIDS];

char serialBuffer[64];
size_t bufferIndex = 0;
bool discardLine = false;

void solenoidOff(int index) {
    digitalWrite(SOLENOID_PINS[index], LOW);

    solenoids[index].active = false;
    solenoids[index].lastOffTime = millis();
}

bool solenoidOn(int index, uint32_t duration) {
    if (index < 0 || index >= NUM_SOLENOIDS) {
        return false;
    }

    Solenoid &s = solenoids[index];
    uint32_t now = millis();

    // Do not interrupt an existing pulse.
    if (s.active) {
        return false;
    }

    // Allow the valve to close before firing again.
    if (s.hasPlayed && now - s.lastOffTime < REST_TIME) {
        return false;
    }

    duration = constrain(duration, MIN_ONTIME, MAX_ONTIME);

    s.active = true;
    s.hasPlayed = true;
    s.startTime = now;
    s.duration = duration;

    digitalWrite(SOLENOID_PINS[index], HIGH);

    return true;
}

void stopAll() {
    for (int i = 0; i < NUM_SOLENOIDS; i++) {
        solenoidOff(i);
    }
}

void updateSolenoids() {
    uint32_t now = millis();

    for (int i = 0; i < NUM_SOLENOIDS; i++) {
        Solenoid &s = solenoids[i];

        if (s.active && now - s.startTime >= s.duration) {
            solenoidOff(i);
        }
    }
}

void processCommand(const char *command) {
    int number;
    unsigned long duration;

    if (sscanf(command, "PLAY %d %lu",
               &number, &duration) == 2) {

        // External solenoid numbering starts at 1.
        if (number < 1 || number > NUM_SOLENOIDS ||
            duration < MIN_ONTIME ||
            duration > MAX_ONTIME) {
            Serial.println("INVALID");
            return;
        }

        if (!solenoidOn(number - 1, duration)) {
            Serial.print("SKIPPED ");
            Serial.println(number);
        }
    }
    else if (strcmp(command, "STOP") == 0) {
        stopAll();
        Serial.println("STOPPED");
    }
    else if (strcmp(command, "PING") == 0) {
        Serial.println("READY");
    }
    else {
        Serial.println("INVALID");
    }
}

void readSerial() {
    // Limit work per iteration so valve timers stay responsive.
    int budget = 128;

    while (Serial.available() && budget-- > 0) {
        char c = Serial.read();

        if (c == '\r') {
            continue;
        }

        if (c == '\n') {
            if (!discardLine && bufferIndex > 0) {
                serialBuffer[bufferIndex] = '\0';
                processCommand(serialBuffer);
            }

            bufferIndex = 0;
            discardLine = false;
        }
        else if (!discardLine) {
            if (bufferIndex < sizeof(serialBuffer) - 1) {
                serialBuffer[bufferIndex++] = c;
            }
            else {
                discardLine = true;
            }
        }
    }
}

void setup() {
    for (int i = 0; i < NUM_SOLENOIDS; i++) {
        pinMode(SOLENOID_PINS[i], OUTPUT);
        digitalWrite(SOLENOID_PINS[i], LOW);
    }

    Serial.begin(BAUD_RATE);
    Serial.println("READY");
}

void loop() {
    updateSolenoids();
    readSerial();
    // solenoidOn(1, 100);
}
