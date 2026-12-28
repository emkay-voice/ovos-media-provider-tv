# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""OVOS' messagebus, from before there is one. OCP has none for its providers, so it comes later, or never; the channels and
their providers are here at once."""
import threading


class Bus:
    def __init__(self):
        self._real, self._heard, self._lock = None, [], threading.Lock()

    def plug(self, bus):
        """Here it is. False: there was one already."""
        with self._lock:
            if self._real is not None:
                return False
            self._real = bus
            for name, handler in self._heard:
                bus.on(name, handler)
            return True

    @property
    def plugged(self):
        return self._real is not None

    def on(self, name, handler):
        with self._lock:
            self._heard.append((name, handler))
            if self._real is not None:
                self._real.on(name, handler)

    def remove(self, name, handler):
        with self._lock:
            if (name, handler) in self._heard:
                self._heard.remove((name, handler))
                if self._real is not None:
                    self._real.remove(name, handler)

    def emit(self, message):
        if self._real is not None:
            self._real.emit(message)
