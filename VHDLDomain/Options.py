# ==================================================================================================================== #
# __     ___   _ ____  _     ____                        _                                                             #
# \ \   / / | | |  _ \| |   |  _ \  ___  _ __ ___   __ _(_)_ __                                                        #
#  \ \ / /| |_| | | | | |   | | | |/ _ \| '_ ` _ \ / _` | | '_ \                                                       #
#   \ V / |  _  | |_| | |___| |_| | (_) | | | | | | (_| | | | | |                                                      #
#    \_/  |_| |_|____/|_____|____/ \___/|_| |_| |_|\__,_|_|_| |_|                                                      #
#                                                                                                                      #
# ==================================================================================================================== #
# Authors:                                                                                                             #
#   Patrick Lehmann                                                                                                    #
#                                                                                                                      #
# License:                                                                                                             #
# ==================================================================================================================== #
# Copyright 2026-2026 Patrick Lehmann - Boetzingen, Germany                                                            #
#                                                                                                                      #
# Licensed under the Apache License, Version 2.0 (the "License");                                                      #
# you may not use this file except in compliance with the License.                                                     #
# You may obtain a copy of the License at                                                                              #
#                                                                                                                      #
#   http://www.apache.org/licenses/LICENSE-2.0                                                                         #
#                                                                                                                      #
# Unless required by applicable law or agreed to in writing, software                                                  #
# distributed under the License is distributed on an "AS IS" BASIS,                                                    #
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.                                             #
# See the License for the specific language governing permissions and                                                  #
# limitations under the License.                                                                                       #
#                                                                                                                      #
# SPDX-License-Identifier: Apache-2.0                                                                                  #
# ==================================================================================================================== #
#
"""
Options of a directive, which are handed over to the directives it describes objects with.

``vhdl:library`` describes its design units by the directives ``vhdl:entity``, ``vhdl:package``, ... . An option named
as such a directive has that directive's options as value:

.. code-block:: rst

   .. vhdl:library:: lib_Utilities
      :entity:
         :symbol: show
         :architectures: multiple
      :package:

docutils passes the value of such an option as text, :func:`parseOptions` converts it.

:func:`parseBoolean` converts the value of an option, which is switched by ``yes`` and ``no``.
"""
from __future__           import annotations

from re                   import compile as re_compile
from textwrap             import dedent
from typing               import Any, Callable, Mapping, Optional as Nullable

from pyTooling.Decorators import export


_OPTION = re_compile(r":(?P<name>[^\s:]+):(?:\s+(?P<value>.*))?")
"""A line starting an option, e.g. ``:style: list``."""


@export
def parseBoolean(argument: Nullable[str]) -> bool:
	"""
	Convert the value of an option written as ``yes`` or ``no``.

	:param argument:    The option's value.
	:returns:           ``True`` for ``yes`` or ``true``, ``False`` for ``no`` or ``false``.
	:raises ValueError: If the value is something else, or missing.
	"""
	value = "" if argument is None else argument.strip().lower()
	if value in ("yes", "true"):
		return True
	elif value in ("no", "false"):
		return False

	raise ValueError(f"'{value}' is not a boolean value (yes/true, no/false).")


@export
def optionsOf(directiveName: str) -> dict[str, Callable[[Nullable[str]], Any]]:
	"""
	Return the options of a directive, which can be handed over to it.

	Option ``design`` isn't one of them: the directive handing over the options sets it.

	:param directiveName: The directive's name in the domain, as ``entity``.
	:returns:             The conversion function per option.
	"""
	from VHDLDomain       import VHDLDomain

	options = dict(VHDLDomain.directives[directiveName].option_spec)  # type: ignore[attr-defined]
	del options["design"]

	return options


@export
def convertOptions(directiveName: str, options: Mapping[str, Nullable[str]]) -> dict[str, Any]:
	"""
	Convert the values of options handed over to a directive, as docutils converts a directive's options.

	:param directiveName: The directive's name in the domain, as ``entity``.
	:param options:       The options' values as text, ``None`` for an option without value.
	:returns:             The converted values by option name.
	:raises ValueError:   If the directive has no such option.
	:raises ValueError:   If a value isn't valid for its option.
	"""
	converters = optionsOf(directiveName)
	result:    dict[str, Any] = {}
	for name, value in options.items():
		if (converter := converters.get(name, None)) is None:
			raise ValueError(f"'vhdl:{directiveName}' has no option ':{name}:', options: {', '.join(converters)}.")

		try:
			result[name] = converter(value)
		except (TypeError, ValueError) as cause:
			raise ValueError(f"Option ':{name}:' of 'vhdl:{directiveName}': {cause}") from cause

	return result


@export
def parseOptions(directiveName: str, text: Nullable[str]) -> dict[str, Any]:
	"""
	Parse the options handed over to a directive, the text docutils passes as value of an option.

	Each option starts a line, as ``:symbol: show``; the indented lines following it belong to its value.

	:param directiveName: The directive's name in the domain, as ``entity``.
	:param text:          The options, or ``None``, if none are given.
	:returns:             The converted values by option name.
	:raises ValueError:   If a line is neither an option nor the continuation of an option's value.
	:raises ValueError:   If an option is given twice.
	:raises ValueError:   If the directive has no such option.
	:raises ValueError:   If a value isn't valid for its option.
	"""
	firstLines:    dict[str, str]       = {}
	continuations: dict[str, list[str]] = {}
	name = ""
	for line in () if text is None else text.splitlines():
		if (match := _OPTION.fullmatch(line)) is not None:
			if (name := match["name"].lower()) in firstLines:
				raise ValueError(f"Option ':{name}:' of 'vhdl:{directiveName}' is given twice.")

			firstLines[name] =    match["value"] or ""
			continuations[name] = []
		elif name != "" and line[:1].isspace():
			continuations[name].append(line)
		else:
			raise ValueError(f"'{line}' isn't an option of 'vhdl:{directiveName}', e.g. ':style: list'.")

	options: dict[str, Nullable[str]] = {}
	for name, firstLine in firstLines.items():
		continuation =  dedent("\n".join(continuations[name]))
		value =         f"{firstLine}\n{continuation}".strip()
		options[name] = value if value != "" else None

	return convertOptions(directiveName, options)


@export
def optionsParser(directiveName: str) -> Callable[[Nullable[str]], dict[str, Any]]:
	"""
	Create the conversion function of an option, whose value are the options handed over to a directive.

	:param directiveName: The directive's name in the domain, as ``entity``.
	:returns:             The conversion function, for a directive's ``option_spec``.
	"""
	def parse(text: Nullable[str]) -> dict[str, Any]:
		"""
		Nested function parsing the option's value.

		:param text: The option's value.
		:returns:    The converted values by option name.
		"""
		return parseOptions(directiveName, text)

	return parse
