/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.organisation.holiday.service;

import org.apache.fineract.infrastructure.core.data.EnumOptionData;
import org.apache.fineract.organisation.holiday.domain.HolidayStatusType;
import org.apache.fineract.organisation.holiday.domain.RescheduleType;

public final class HolidayEnumerations {

    private HolidayEnumerations() {

    }

    public static EnumOptionData holidayStatusType(final int id) {
        return holidayStatusType(HolidayStatusType.fromInt(id));
    }

    public static EnumOptionData holidayStatusType(final HolidayStatusType type) {
        return switch (type) {
            case INVALID ->
                new EnumOptionData(HolidayStatusType.INVALID.getValue().longValue(), HolidayStatusType.INVALID.getCode(), "Invalid");
            case PENDING_FOR_ACTIVATION -> new EnumOptionData(HolidayStatusType.PENDING_FOR_ACTIVATION.getValue().longValue(),
                    HolidayStatusType.PENDING_FOR_ACTIVATION.getCode(), "Pending for activation");
            case ACTIVE ->
                new EnumOptionData(HolidayStatusType.ACTIVE.getValue().longValue(), HolidayStatusType.ACTIVE.getCode(), "Active");
            case DELETED ->
                new EnumOptionData(HolidayStatusType.DELETED.getValue().longValue(), HolidayStatusType.DELETED.getCode(), "Deleted");
        };
    }

    public static EnumOptionData rescheduleType(final int id) {
        return rescheduleType(RescheduleType.fromInt(id));
    }

    public static EnumOptionData rescheduleType(final RescheduleType type) {
        return switch (type) {
            case RESCHEDULETONEXTREPAYMENTDATE -> new EnumOptionData(RescheduleType.RESCHEDULETONEXTREPAYMENTDATE.getValue().longValue(),
                    RescheduleType.RESCHEDULETONEXTREPAYMENTDATE.getCode(), "Reschedule to next repayment date");
            case RESCHEDULETOSPECIFICDATE -> new EnumOptionData(RescheduleType.RESCHEDULETOSPECIFICDATE.getValue().longValue(),
                    RescheduleType.RESCHEDULETOSPECIFICDATE.getCode(), "Reschedule to specified date");

            default -> new EnumOptionData(RescheduleType.INVALID.getValue().longValue(), RescheduleType.INVALID.getCode(), "Invalid");
        };
    }
}
